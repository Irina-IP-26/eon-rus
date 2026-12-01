(() => {
 const track=document.querySelector('.akb-certificates-track');
 if(!track)return;
 const buttons=[...document.querySelectorAll('[data-cert-step]')];
 const update=()=>buttons.forEach(b=>{b.disabled=Number(b.dataset.certStep)<0 ? track.scrollLeft<=1 : track.scrollLeft+track.clientWidth>=track.scrollWidth-1;});
 buttons.forEach(b=>b.addEventListener('click',()=>{const card=track.querySelector('.akb-certificate');track.scrollBy({left:Number(b.dataset.certStep)*(card.getBoundingClientRect().width+20),behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});}));
 // Keep native touch scrolling; add grab-to-scroll for a mouse.
 let drag=null;
 let suppressClick=false;
 track.addEventListener('dragstart',event=>event.preventDefault());
 track.addEventListener('pointerdown',event=>{
  if(event.pointerType!=='mouse'||event.button!==0)return;
  suppressClick=false;
  drag={id:event.pointerId,x:event.clientX,left:track.scrollLeft,moved:false};
 });
 track.addEventListener('pointermove',event=>{
  if(!drag||event.pointerId!==drag.id)return;
  const dx=event.clientX-drag.x;
  if(!drag.moved&&Math.abs(dx)<5)return;
  if(!drag.moved){
   drag.moved=true;
   track.classList.add('is-dragging');
   track.setPointerCapture(event.pointerId);
  }
  event.preventDefault();
  track.scrollLeft=drag.left-dx;
 });
 const finishDrag=event=>{
  if(!drag||event.pointerId!==drag.id)return;
  suppressClick=drag.moved;
  drag=null;
  track.classList.remove('is-dragging');
  if(track.hasPointerCapture(event.pointerId))track.releasePointerCapture(event.pointerId);
  update();
 };
 track.addEventListener('pointerup',finishDrag);
 track.addEventListener('pointercancel',finishDrag);
 track.addEventListener('lostpointercapture',finishDrag);
 track.addEventListener('pointerleave',event=>{if(drag&&!drag.moved)finishDrag(event);});
 track.addEventListener('click',event=>{
  if(!suppressClick||event.detail===0)return;
  event.preventDefault();
  event.stopPropagation();
  suppressClick=false;
 },true);
 track.addEventListener('scroll',update,{passive:true});window.addEventListener('resize',update);update();
})();
