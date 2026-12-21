// Local equirectangular diagram for orientation. No outside map tiles.
export function streetMap(svg,data,p) {
  svg.replaceChildren();
  const point=(x,y)=>[180+(x-p[1])*.078,110-(y-p[2])*.111];
  function draw(type,atts,text='') {
    const shape=document.createElementNS('http://www.w3.org/2000/svg',type);
    for (const [key,val] of Object.entries(atts)) shape.setAttribute(key,val);
    shape.textContent=text;svg.append(shape);
  }
  const labels=new Map();
  for (const [street,points] of data.lines) {
    const path=[];
    for(let i=0;i<points.length;i+=2){
      const [x,y]=point(points[i],points[i+1]);
      path.push([x,y]);
    }
    if(path.every(([x])=>x<0)||path.every(([x])=>x>360)||path.every(([,y])=>y<0)||path.every(([,y])=>y>220))continue;
    draw('polyline',{points:path.join(' '),fill:'none',stroke:street===p[3]?'#efd393':'#fffbef','stroke-width':15});
    const start=path[0],end=path.at(-1);
    const x=(start[0]+end[0])/2,y=(start[1]+end[1])/2;
    if(x>47&&x<310&&y>25&&y<195 && Math.hypot(x-180,y-110)>35 && !labels.has(street)){
      const angle=Math.atan((end[1]-start[1])/(end[0]-start[0]))*180/Math.PI;
      labels.set(street,{x,y,angle});
    }
  }
  const nearest=data.poles.filter(q=>q[0]!==p[0]).map(q=>{
    const [x,y]=point(q[1],q[2]);
    return [Math.hypot(x-180,y-110),q,x,y];
  }).filter(([d])=>d<260).sort((a,b)=>a[0]-b[0]);
  for(const [,,x,y] of nearest)draw('circle',{cx:x,cy:y,r:2.8,fill:'#42627b'});
  for(const [n,{x,y,angle}] of labels){
    draw('text',{x,y,transform:'rotate('+angle+' '+x+' '+y+')',fill:'#162a45','font-size':11,'text-anchor':'middle','stroke':'#fffdf2','stroke-width':4,'paint-order':'stroke'},data.names[n][1]);
  }
  draw('path',{d:'M180 111q-14 -17 -14 -23a14 14 0 1 1 28 0q0 6 -14 23',fill:'#cc322c',stroke:'#fff','stroke-width':2});
  draw('circle',{cx:180,cy:88,r:5,fill:'#fff'});
  draw('rect',{x:10,y:180,width:72,height:32,rx:6,fill:'#fefbf3'});
  draw('path',{d:'M19 201v4h50v-4',stroke:'#172943','stroke-width':2,fill:'none'});
  draw('text',{x:32,y:196,'font-size':12,fill:'#172943'},'50 m');
  draw('circle',{cx:336,cy:23,r:17,fill:'#172943'});
  draw('path',{d:'M336 10l-5 8h10z',fill:'#fff'});
  draw('text',{x:332,y:33,fill:'#fff','font-size':12},'N');
  return nearest;
}
