// The lie of the land: heights every 50 m across the whole island, on the same triangles the ground is drawn with.
import { unzlibSync } from 'fflate';

export class Ground {
  constructor(head, h) {
    [this.nx, this.ny, this.x0, this.y0, this.c] = head;
    this.h = h;
  }

  static read(buffer) {
    const b = unzlibSync(new Uint8Array(buffer)), v = new DataView(b.buffer, b.byteOffset);
    const nx = v.getInt32(0, true), ny = v.getInt32(4, true), h = new Int16Array(nx * ny);
    for (let j = 0, at = 20, k = 0; j < ny; j++) {
      for (let i = 0, sum = 0; i < nx; i++, at += 2) h[k++] = sum += v.getInt16(at, true);
    }
    return new Ground([nx, ny, v.getFloat32(8, true), v.getFloat32(12, true), v.getFloat32(16, true)], h);
  }

  get head() { return [this.nx, this.ny, this.x0, this.y0, this.c]; }

  /** Height above the sea in metres. Each square is split from its south-west to its north-east corner. */
  at(x, y) {
    const { nx, ny, h } = this;
    const fx = Math.min(Math.max((x - this.x0) / this.c, 0), nx - 1.001), fy = Math.min(Math.max((y - this.y0) / this.c, 0), ny - 1.001);
    const i = fx | 0, j = fy | 0, u = fx - i, v = fy - j, k = j * nx + i;
    const a = h[k], b = h[k + 1], c = h[k + nx], d = h[k + nx + 1];
    return 0.05 * (u >= v ? a + (b - a) * u + (d - b) * v : a + (d - c) * u + (c - a) * v);
  }
}
