/** "01_Leave_Policy.pdf" → "01 Leave Policy": easier to read, and it wraps between words. */
export function displayName(fileName: string): string {
  return fileName.replace(/\.pdf$/i, '').replace(/_+/g, ' ')
}
