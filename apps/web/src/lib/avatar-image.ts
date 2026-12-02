/** The side of the square picture that is sent to the server, in pixels. */
export const AVATAR_SIDE = 256;

function load(file: File): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      URL.revokeObjectURL(url);
      resolve(image);
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("not an image"));
    };
    image.src = url;
  });
}

/**
 * Turns a chosen file into a small square JPEG, base64: the middle of the
 * picture, 256 by 256. Redrawing it also drops whatever the camera wrote into
 * the file (place, device). Rejects when the file is not a picture.
 */
export async function toAvatar(file: File): Promise<string> {
  const image = await load(file);
  const side = Math.min(image.naturalWidth, image.naturalHeight);
  if (side === 0) {
    throw new Error("empty image");
  }
  const canvas = document.createElement("canvas");
  canvas.width = AVATAR_SIDE;
  canvas.height = AVATAR_SIDE;
  const context = canvas.getContext("2d");
  if (context === null) {
    throw new Error("no canvas");
  }
  context.drawImage(
    image,
    (image.naturalWidth - side) / 2,
    (image.naturalHeight - side) / 2,
    side,
    side,
    0,
    0,
    AVATAR_SIDE,
    AVATAR_SIDE,
  );
  const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
  const comma = dataUrl.indexOf(",");
  if (!dataUrl.startsWith("data:image/jpeg") || comma < 0) {
    throw new Error("no jpeg");
  }
  return dataUrl.slice(comma + 1);
}
