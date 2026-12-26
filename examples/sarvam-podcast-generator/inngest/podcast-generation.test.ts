import { expect, it } from 'vitest';
import { chunkContent } from './podcast-generation';

const withoutSpaces = (text: string) => text.replace(/\s/g, '');

it.each([
  ['danda sentences', 'यह एक वाक्य है। '.repeat(50)],
  ['danda sentences with one full stop', 'यह एक वाक्य है। '.repeat(25) + 'Version 2. ' + 'यह एक वाक्य है। '.repeat(25)],
  ['English sentences', 'This is a sentence. '.repeat(50)],
  ['text that ends without punctuation', 'This is a sentence. '.repeat(50) + 'Closing heading'],
])('splits %s into bounded chunks without losing text', (_, content) => {
  const chunks = chunkContent(content, 50);

  expect(chunks.length).toBeGreaterThan(1);
  expect(Math.max(...chunks.map(chunk => chunk.length))).toBeLessThanOrEqual(200); // 4 characters per token
  expect(withoutSpaces(chunks.join(''))).toBe(withoutSpaces(content));
});
