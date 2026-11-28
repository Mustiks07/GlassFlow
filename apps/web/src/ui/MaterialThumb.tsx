/** Decorative image; the adjacent live material name is the source of truth. */
export function MaterialThumb({ material, large=false }: { material?: string|null; large?: boolean }) {
  const text=(material??'').toLowerCase();
  const name=/mirror|зеркал/.test(text)?'mirror':/reed|рифл/.test(text)?'reeded':/grey|bronze|серое|бронз|дым/.test(text)?'smoked':'clear';
  return <img className={`material-thumb${large?' large':''}`} src={`/design-assets/material-${name}-480.jpg`} alt="" loading="lazy" />;
}
