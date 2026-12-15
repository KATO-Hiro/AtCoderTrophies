import { expect, test } from 'vite-plus/test';

import abridgeScore from './abridgeScore';

test.each([
  [0.9, '0pt'],
  [999, '999pt'],
  [1000, '1.0kpt'],
  [999900, '999.9kpt'],
  [999901, '1.0Mpt'],
  [-1000, '-1.0kpt'],
])('formats %d as %s', (score, expected) => {
  expect(abridgeScore(score)).toBe(expected);
});
