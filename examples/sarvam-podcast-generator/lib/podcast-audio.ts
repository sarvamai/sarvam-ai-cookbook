interface WavAudio {
  format: ArrayBuffer;
  samples: ArrayBuffer;
}

// Walks the RIFF chunks instead of assuming a 44-byte header, because a WAV file
// can carry extra chunks (such as LIST metadata) before its audio data.
function readWav(file: ArrayBuffer): WavAudio {
  const view = new DataView(file);
  const readTag = (offset: number) => new TextDecoder().decode(file.slice(offset, offset + 4));
  let format: ArrayBuffer | undefined;
  let samples: ArrayBuffer | undefined;

  if (readTag(0) === 'RIFF' && readTag(8) === 'WAVE') {
    let offset = 12;
    while (offset + 8 <= file.byteLength) {
      const id = readTag(offset);
      const size = view.getUint32(offset + 4, true);
      const body = file.slice(offset + 8, offset + 8 + size);
      if (id === 'fmt ') format = body;
      if (id === 'data') samples = body;
      offset += 8 + size + (size % 2); // chunks are padded to an even length
    }
  }

  if (!format || !samples) throw new Error('Segment audio is not a valid WAV file');
  return { format, samples };
}

function uint32(value: number): ArrayBuffer {
  const buffer = new ArrayBuffer(4);
  new DataView(buffer).setUint32(0, value, true);
  return buffer;
}

// Joins WAV files into one, in order. They must share the same sample rate,
// channels and bit depth, which holds for segments from one generation job.
export function mergeWavFiles(files: ArrayBuffer[]): Blob {
  const segments = files.map(readWav);
  const formats = new Set(segments.map(({ format }) => new Uint8Array(format).join()));
  if (formats.size !== 1) throw new Error('Segments do not share one audio format');

  const { format } = segments[0];
  const samples = segments.map(segment => segment.samples);
  const dataSize = samples.reduce((total, part) => total + part.byteLength, 0);

  return new Blob(
    [
      'RIFF', uint32(20 + format.byteLength + dataSize), 'WAVE',
      'fmt ', uint32(format.byteLength), format,
      'data', uint32(dataSize), ...samples,
    ],
    { type: 'audio/wav' }
  );
}

// Segment URLs are either data URLs or UploadThing text files that contain one.
export async function fetchSegmentAudio(audioUrl: string): Promise<ArrayBuffer> {
  const response = await fetch(audioUrl);
  if (!response.ok) throw new Error(`Failed to fetch segment audio: ${response.status}`);

  const body = await response.blob();
  if ((await body.slice(0, 5).text()) === 'data:') return fetchSegmentAudio(await body.text());
  return body.arrayBuffer();
}
