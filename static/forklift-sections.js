(() => {
 // Two seamless rows, matching the original 1500 px / 20 s motion.
 document.querySelectorAll('.akb-brand-row').forEach(row=>{
  const group=row.querySelector('.akb-brand-group');
  const brandTrack=row.querySelector('.akb-brand-track');
  if(!group||!brandTrack)return;
  const copy=group.cloneNode(true);
  copy.setAttribute('aria-hidden','true');
  copy.querySelectorAll('img').forEach(img=>img.alt='');
  brandTrack.append(copy);
  const size=()=>row.style.setProperty('--brand-duration',`${group.getBoundingClientRect().width/75}s`);
  new ResizeObserver(size).observe(group);
  size();
 });
})();
