"""Embed audio in a python-pptx slide, the way PowerPoint stores an inserted audio file.

python-pptx can embed video but has no API for audio. An audio clip in a .pptx is
a picture (the speaker icon) whose properties link to the audio, plus a media
node in the slide's timing so the clip can be played in a slide show. This adds
the icon with python-pptx and then those two pieces of XML.
"""

import io

from pptx.media import SPEAKER_IMAGE_BYTES, Video
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches

# python-pptx's speaker image is 120 x 55 pixels.
ICON_WIDTH = Inches(0.96)
ICON_HEIGHT = Inches(0.44)
ICON_MARGIN = Inches(0.2)

_MEDIA_EXTENSION_URI = "{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}"
_P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"


def add_audio(slide, wav: bytes):
    """Add the WAV audio in `wav` to `slide` as a speaker icon in the bottom right corner.

    Clicking the icon plays the audio. Returns the icon's picture shape.
    """
    part = slide.part
    media_part = part.package.get_or_add_media_part(
        Video.from_blob(wav, "audio/wav", "narration.wav")
    )
    # Like PowerPoint, relate the slide to the file twice: a:audioFile below uses
    # the audio relationship and p14:media (PowerPoint 2010 and later) the media one.
    media_rId = part.relate_to(media_part, RT.MEDIA)
    audio_rId = part.relate_to(media_part, RT.AUDIO)

    presentation = part.package.presentation_part.presentation
    icon = slide.shapes.add_picture(
        io.BytesIO(SPEAKER_IMAGE_BYTES),
        presentation.slide_width - ICON_WIDTH - ICON_MARGIN,
        presentation.slide_height - ICON_HEIGHT - ICON_MARGIN,
        ICON_WIDTH,
        ICON_HEIGHT,
    )
    icon.name = "Narration"

    nv_pic_pr = icon.element.nvPicPr
    nv_pic_pr.cNvPr.append(parse_xml(
        f'<a:hlinkClick {nsdecls("a", "r")} r:id="" action="ppaction://media"/>'
    ))
    nv_pic_pr.nvPr.append(parse_xml(
        f'<a:audioFile {nsdecls("a", "r")} r:link="{audio_rId}"/>'
    ))
    nv_pic_pr.nvPr.append(parse_xml(
        f'<p:extLst {nsdecls("p", "r")}>'
        f'<p:ext uri="{_MEDIA_EXTENSION_URI}">'
        f'<p14:media xmlns:p14="{_P14}" r:embed="{media_rId}"/>'
        "</p:ext>"
        "</p:extLst>"
    ))

    timing = slide.element.get_or_add_childTnLst()
    next_cTn_id = max(int(id_) for id_ in slide.element.xpath("./p:timing//p:cTn/@id")) + 1
    timing.append(parse_xml(
        f'<p:audio {nsdecls("p")}>'
        '<p:cMediaNode vol="80000">'
        f'<p:cTn id="{next_cTn_id}" fill="hold" display="0">'
        '<p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
        "</p:cTn>"
        f'<p:tgtEl><p:spTgt spid="{icon.shape_id}"/></p:tgtEl>'
        "</p:cMediaNode>"
        "</p:audio>"
    ))
    return icon
