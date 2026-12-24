import { afterEach, describe, expect, it, vi } from 'vitest';
import { fetchSegmentAudio, mergeWavFiles } from './podcast-audio';

function chunk(id: string, body: Buffer): Buffer {
  const header = Buffer.alloc(8);
  header.write(id);
  header.writeUInt32LE(body.length, 4);
  return Buffer.concat([header, body, Buffer.alloc(body.length % 2)]);
}

function wav(
  samples: number[],
  { sampleRate = 22050, extraChunk = Buffer.alloc(0) }: { sampleRate?: number; extraChunk?: Buffer } = {}
): ArrayBuffer {
  const format = Buffer.alloc(16);
  format.writeUInt16LE(1, 0); // PCM
  format.writeUInt16LE(1, 2); // mono
  format.writeUInt32LE(sampleRate, 4);
  format.writeUInt32LE(sampleRate * 2, 8);
  format.writeUInt16LE(2, 12);
  format.writeUInt16LE(16, 14);
  const data = Buffer.from(Int16Array.from(samples).buffer);
  const body = Buffer.concat([Buffer.from('WAVE'), chunk('fmt ', format), extraChunk, chunk('data', data)]);
  return new Uint8Array(chunk('RIFF', body)).buffer;
}

// toEqual() ignores the contents of a bare ArrayBuffer, so compare bytes instead.
function bytes(audio: ArrayBuffer): number[] {
  return [...new Uint8Array(audio)];
}

function toDataUrl(audio: ArrayBuffer): string {
  return `data:audio/wav;base64,${Buffer.from(audio).toString('base64')}`;
}

describe('mergeWavFiles', () => {
  it('joins the samples of every segment in order under one header', async () => {
    const merged = mergeWavFiles([wav([1, 2]), wav([3]), wav([4, 5, 6])]);

    expect(merged.type).toBe('audio/wav');
    expect(bytes(await merged.arrayBuffer())).toEqual(bytes(wav([1, 2, 3, 4, 5, 6])));
  });

  it('leaves out extra chunks stored before the audio data', async () => {
    const extraChunk = chunk('LIST', Buffer.from('INFO odd!')); // odd length, so it is padded

    const merged = mergeWavFiles([wav([1, 2], { extraChunk }), wav([3, 4])]);

    expect(bytes(await merged.arrayBuffer())).toEqual(bytes(wav([1, 2, 3, 4])));
  });

  it('rejects segments that do not share one audio format', () => {
    expect(() => mergeWavFiles([wav([1]), wav([2], { sampleRate: 8000 })])).toThrow(
      'Segments do not share one audio format'
    );
  });

  it('rejects audio that is not WAV', () => {
    const mp3 = new Uint8Array(Buffer.from('ID3 not a wav file')).buffer;

    expect(() => mergeWavFiles([wav([1]), mp3])).toThrow('Segment audio is not a valid WAV file');
  });
});

describe('fetchSegmentAudio', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('decodes a data URL', async () => {
    const audio = wav([1, 2, 3]);

    expect(bytes(await fetchSegmentAudio(toDataUrl(audio)))).toEqual(bytes(audio));
  });

  it('follows an UploadThing text file to the data URL inside it', async () => {
    const audio = wav([1, 2, 3]);
    const realFetch = fetch;
    vi.stubGlobal('fetch', (url: string) =>
      url === 'https://utfs.io/f/segment-1'
        ? Promise.resolve(new Response(toDataUrl(audio)))
        : realFetch(url)
    );

    expect(bytes(await fetchSegmentAudio('https://utfs.io/f/segment-1'))).toEqual(bytes(audio));
  });

  it('reports a failed request instead of returning the error page as audio', async () => {
    vi.stubGlobal('fetch', async () => new Response('Not found', { status: 404 }));

    await expect(fetchSegmentAudio('https://utfs.io/f/deleted')).rejects.toThrow(
      'Failed to fetch segment audio: 404'
    );
  });
});
