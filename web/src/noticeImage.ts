const MAX_EDGE = 1600;
const QUALITY = 0.85;

/**
 * Shrink a selected notice image in the browser and re-encode as JPEG.
 * Drawing to a canvas strips EXIF location data and keeps phone photos under the 2.2 MB limit.
 */
export async function shrinkNoticeImage(file: File): Promise<Blob> {
  if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
    throw new Error("Choose a PNG, JPEG or WebP image.");
  }
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file);
  } catch {
    throw new Error("Midas could not open that image. Try another photo.");
  }
  try {
    const scale = Math.min(1, MAX_EDGE / Math.max(bitmap.width, bitmap.height));
    const width = Math.max(1, Math.round(bitmap.width * scale));
    const height = Math.max(1, Math.round(bitmap.height * scale));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Your browser could not prepare that image.");
    ctx.drawImage(bitmap, 0, 0, width, height);
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", QUALITY));
    if (!blob) throw new Error("Your browser could not prepare that image.");
    if (blob.size > 2_000_000) throw new Error("That image is still too large after shrinking.");
    return blob;
  } finally {
    bitmap.close();
  }
}
