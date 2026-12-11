#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Writes one 1024x1024 PNG to /output/entry.png: inside a fridge at 3 a.m.,
the food's secret disco party has just been caught -- a cheese wedge frozen
mid-dance under a disco-ball bulb, a milk carton DJ, a carrot and a pickle
with party hats staring guiltily at whoever opened the door, and one egg
still breakdancing, oblivious. A wall clock reads 3:00. No words.

Pure Python standard library only: a small supersampling rasterizer
(2x, box-downsampled) and a hand-written PNG encoder. No PIL, no network,
no fonts, no external files. Deterministic: byte-identical output every run.

Run:  python3 main.py        (writes /output/entry.png)
For local testing, ENTRY_OUTPUT=/some/path/entry.png overrides the path.
"""
import os, shutil

import math, zlib, struct

SS=2; W=1024; H=1024
def C(h): return tuple(int(h[i:i+2],16) for i in (0,2,4))
INK=C("14202e"); DARK=C("0a1420")

_TABLES={}
def _table(src,a):
    k=(src,a)
    t=_TABLES.get(k)
    if t is None:
        ia=255-a
        t=bytes((src*a+v*ia)//255 for v in range(256)); _TABLES[k]=t
    return t
def _avg2(a,b):
    ai=int.from_bytes(a,"big"); bi=int.from_bytes(b,"big")
    n=len(a); m7=int.from_bytes(b"\x7f"*n,"big")
    return ((ai&bi)+(((ai^bi)>>1)&m7)).to_bytes(n,"big")

class Canvas:
    def __init__(self):
        self.w=W*SS; self.h=H*SS
        self.planes=[[bytearray(self.w) for _ in range(self.h)] for _ in range(3)]
    def span(self,y,x0,x1,col,a=255):
        if y<0 or y>=self.h: return
        x0=max(0,x0); x1=min(self.w-1,x1)
        if x1<x0: return
        n=x1-x0+1
        if a>=255:
            for ch in range(3):
                self.planes[ch][y][x0:x1+1]=bytes((col[ch],))*n
        else:
            for ch in range(3):
                row=self.planes[ch][y]
                row[x0:x1+1]=bytes(row[x0:x1+1]).translate(_table(col[ch],a))
    def rect(self,x,y,w,h,col,a=255):
        X,Y=int(x*SS),int(y*SS); X2,Y2=int((x+w)*SS)-1,int((y+h)*SS)-1
        for yy in range(Y,Y2+1): self.span(yy,X,X2,col,a)
    def ellipse(self,cx,cy,rx,ry,col,a=255):
        Y0,Y1=int((cy-ry)*SS),int((cy+ry)*SS)
        for yy in range(Y0,Y1+1):
            dy=((yy/SS)-cy)/ry
            if abs(dy)>1: continue
            dx=rx*math.sqrt(1-dy*dy)
            self.span(yy,int((cx-dx)*SS),int((cx+dx)*SS),col,a)
    def circle(self,cx,cy,r,col,a=255): self.ellipse(cx,cy,r,r,col,a)
    def poly(self,pts,col,a=255):
        ys=[p[1] for p in pts]; Y0,Y1=int(min(ys)*SS),int(max(ys)*SS)
        n=len(pts)
        for yy in range(Y0,Y1+1):
            y=yy/SS; xs=[]
            for i in range(n):
                x1,y1=pts[i]; x2,y2=pts[(i+1)%n]
                if (y1<=y<y2) or (y2<=y<y1):
                    xs.append(x1+(y-y1)*(x2-x1)/(y2-y1))
            xs.sort()
            for i in range(0,len(xs)-1,2):
                self.span(yy,int(xs[i]*SS),int(xs[i+1]*SS),col,a)
    def line(self,x1,y1,x2,y2,w,col,a=255):
        dx,dy=x2-x1,y2-y1; L=math.hypot(dx,dy) or 1
        nx,ny=-dy/L*w/2,dx/L*w/2
        self.poly([(x1+nx,y1+ny),(x2+nx,y2+ny),(x2-nx,y2-ny),(x1-nx,y1-ny)],col,a)
        self.circle(x1,y1,w/2,col,a); self.circle(x2,y2,w/2,col,a)
    def rrect(self,x,y,w,h,r,col,a=255):
        self.rect(x+r,y,w-2*r,h,col,a); self.rect(x,y+r,w,h-2*r,col,a)
        for cx,cy in [(x+r,y+r),(x+w-r,y+r),(x+r,y+h-r),(x+w-r,y+h-r)]:
            self.circle(cx,cy,r,col,a)
    def outline_ellipse(self,cx,cy,rx,ry,col,w=6):
        self.ellipse(cx,cy,rx+w/2,ry+w/2,INK); self.ellipse(cx,cy,rx,ry,col)
    def outline_rrect(self,x,y,w,h,r,col,lw=6):
        self.rrect(x-lw/2,y-lw/2,w+lw,h+lw,r+lw/2,INK); self.rrect(x,y,w,h,r,col)
    def outline_poly(self,pts,col,lw=6):
        self.poly(pts,col)
        n=len(pts)
        for i in range(n):
            x1,y1=pts[i]; x2,y2=pts[(i+1)%n]
            self.line(x1,y1,x2,y2,lw,INK)
    def arc(self,cx,cy,r,a0,a1,w,col):
        steps=max(8,int(abs(a1-a0)*r/6))
        prev=None
        for i in range(steps+1):
            t=a0+(a1-a0)*i/steps
            p=(cx+r*math.cos(t),cy+r*math.sin(t))
            if prev: self.line(prev[0],prev[1],p[0],p[1],w,col)
            prev=p
    def vgrad(self,x,y,w,h,top,bot):
        for yy in range(int(y),int(y+h)):
            t=(yy-y)/max(1,h)
            col=tuple(int(top[i]+(bot[i]-top[i])*t) for i in range(3))
            self.rect(x,yy,w,1,col)
    def glow(self,cx,cy,r,col,amax=90,layers=28):
        for i in range(layers,0,-1):
            rr=r*i/layers
            a=int(amax*(1-i/layers)**1.5)+4
            self.ellipse(cx,cy,rr,rr*0.92,col,a)
    def png_bytes(self):
        out=bytearray()
        down=[]
        for ch in range(3):
            rows=[]
            for y in range(H):
                r0=bytes(self.planes[ch][y*SS]); r1=bytes(self.planes[ch][y*SS+1])
                h0=_avg2(r0[0::2],r0[1::2]); h1=_avg2(r1[0::2],r1[1::2])
                rows.append(_avg2(h0,h1))
            down.append(rows)
        for y in range(H):
            out.append(0)
            row=bytearray(W*3)
            row[0::3]=down[0][y]; row[1::3]=down[1][y]; row[2::3]=down[2][y]
            out+=row
        def chunk(t,data):
            c=struct.pack(">I",len(data))+t+data
            return c+struct.pack(">I",zlib.crc32(t+data)&0xffffffff)
        ihdr=struct.pack(">IIBBBBB",W,H,8,2,0,0,0)
        return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",ihdr)+
                chunk(b"IDAT",zlib.compress(bytes(out),9))+chunk(b"IEND",b""))

# ---------- shared helpers ----------
def face(cv,cx,cy,s=1.0,look=(0,0),mouth="o",brows="up",cheek=True):
    # eyes: white + pupil looking at viewer (look offset)
    for sgn in (-1,1):
        ex=cx+sgn*34*s
        cv.outline_ellipse(ex,cy,17*s,21*s,C("ffffff"),4*s)
        cv.circle(ex+look[0]*s,cy+look[1]*s,8*s,INK)
        cv.circle(ex+look[0]*s-3*s,cy+look[1]*s-3*s,2.6*s,C("ffffff"))
    if brows=="up":
        cv.line(cx-52*s,cy-34*s,cx-18*s,cy-42*s,6*s,INK)
        cv.line(cx+52*s,cy-34*s,cx+18*s,cy-42*s,6*s,INK)
    elif brows=="cool":
        cv.line(cx-52*s,cy-30*s,cx-18*s,cy-24*s,6*s,INK)
        cv.line(cx+52*s,cy-30*s,cx+18*s,cy-24*s,6*s,INK)
    my=cy+44*s
    if mouth=="o":
        cv.outline_ellipse(cx,my,13*s,16*s,C("7a2e22"),4*s)
        cv.ellipse(cx,my+6*s,8*s,7*s,C("c65a4a"))
    elif mouth=="grin":
        cv.arc(cx,my-12*s,26*s,0.15*math.pi,0.85*math.pi,7*s,INK)
        cv.rect(cx-20*s,my-2*s,40*s,10*s,C("ffffff"))
        cv.line(cx-20*s,my-2*s,cx+20*s,my-2*s,4*s,INK)
    elif mouth=="flat":
        cv.line(cx-18*s,my,cx+18*s,my,7*s,INK)
    elif mouth=="smile":
        cv.arc(cx,my-14*s,24*s,0.2*math.pi,0.8*math.pi,7*s,INK)
    elif mouth=="wobble":
        pts=[(cx-24*s+i*8*s,my+(5*s if i%2 else -5*s)) for i in range(7)]
        for i in range(6): cv.line(pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1],6*s,INK)
    if cheek:
        cv.ellipse(cx-58*s,cy+30*s,14*s,9*s,C("ff9d8a"),110)
        cv.ellipse(cx+58*s,cy+30*s,14*s,9*s,C("ff9d8a"),110)

def arm(cv,x1,y1,x2,y2,col,w=17):
    cv.line(x1,y1,x2,y2,w+7,INK); cv.line(x1,y1,x2,y2,w,col)
    cv.outline_ellipse(x2,y2,w*0.62,w*0.62,col,5)
def leg(cv,x1,y1,x2,y2,col,w=16):
    cv.line(x1,y1,x2,y2,w+7,INK); cv.line(x1,y1,x2,y2,w,col)
    cv.outline_ellipse(x2+8,y2+4,20,11,INK,3)  # shoe

def note(cv,x,y,s,col):
    cv.ellipse(x,y,15*s,11*s,col)
    cv.line(x+13*s,y-2*s,x+13*s,y-52*s,6*s,col)
    cv.poly([(x+13*s,y-52*s),(x+40*s,y-42*s),(x+40*s,y-22*s),(x+13*s,y-32*s)],col)

def cheese(cv,cx,cy,s=1.0,flip=1):
    # wedge: point left-down, tall rind right (flip mirrors x offsets)
    pts=[(cx-150*s*flip,cy+95*s),(cx+130*s*flip,cy-120*s),(cx+130*s*flip,cy+95*s)]
    cv.outline_poly(pts,C("ffc93c"),7*s)
    # rind
    cv.line(cx+130*s*flip,cy-120*s,cx+130*s*flip,cy+95*s,26*s,C("f08c1e"))
    cv.line(cx+130*s*flip,cy-120*s,cx+130*s*flip,cy+95*s,7*s,INK)
    for (hx,hy,hr) in [(-70,50,26),(30,-30,20),(70,55,16),(-15,75,13),(85,-75,13)]:
        cv.ellipse(cx+hx*s*flip,cy+hy*s,hr*s,hr*0.82*s,C("e8a81c"))
        cv.ellipse(cx+hx*s*flip,cy+(hy+4)*s,hr*0.78*s,hr*0.6*s,C("d99413"))

def milk(cv,x,y,w,h):
    # carton: body + gable
    cv.outline_poly([(x,y+70),(x+w/2,y),(x+w,y+70)],C("e8f2f8"),6)
    cv.outline_rrect(x,y+64,w,h-64,8,C("f7fbff"),6)
    cv.rect(x,y+64,w,54,C("3a7bd5"))
    cv.circle(x+w/2,y+91,17,C("ffffff"))
    cv.rect(x,y+h-58,w,34,C("3a7bd5"))
    cv.ellipse(x+w/2,y+34,16,12,C("c94f4f"))

def carrot(cv,cx,cy,s=1.0):
    pts=[(cx-52*s,cy-90*s),(cx+52*s,cy-90*s),(cx+10*s,cy+150*s),(cx-14*s,cy+150*s)]
    cv.outline_poly(pts,C("f57c1f"),6*s)
    for (ly,lw) in [(-30,60),(20,44),(70,30)]:
        cv.line(cx-lw*s/2,cy+ly*s,cx+lw*s/2,cy+(ly+8)*s,6*s,C("c85a10"))
    for dx,ang in [(-34,-0.7),(0,-0.15),(34,0.55)]:
        ex,ey=cx+dx*s+math.sin(ang)*70*s,cy-90*s-math.cos(ang)*78*s
        cv.line(cx+dx*0.4*s,cy-88*s,ex,ey,15*s,C("3f9e4d"))
        cv.ellipse(ex,ey,17*s,26*s,C("4cb85c"))

def egg(cv,cx,cy,s=1.0,col="fff6e8"):
    cv.outline_ellipse(cx,cy,72*s,90*s,C(col),6*s)
    cv.ellipse(cx-26*s,cy-38*s,20*s,32*s,C("ffffff"),160)

def pickle(cv,cx,cy,s=1.0):
    cv.outline_ellipse(cx,cy,46*s,105*s,C("4c9a3f"),6*s)
    for (bx,by) in [(-20,-60),(16,-34),(-14,4),(20,40),(-18,72),(8,-84)]:
        cv.circle(cx+bx*s,cy+by*s,7*s,C("79c25f"))

# ---------- FINAL: caught at the disco, doubled detail ----------
def fridge_final(cv):
    cv.vgrad(0,0,1024,1024,C("050b14"),C("0c1a29"))
    cv.rrect(52,32,920,960,46,C("1d3247"))
    cv.rrect(82,60,860,904,34,C("2c4a63"))
    cv.vgrad(82,60,860,904,C("2c4a63"),C("101f30"))
    cv.rect(82,60,50,904,C("0a1826"),170); cv.rect(892,60,50,904,C("0a1826"),170)
    # tighter, warmer bulb glow: dark 3 a.m. corners, bright heart at the ball
    cv.glow(512,178,330,C("ffd98a"),74,layers=72)
    # top shelf full, middle shelf in two segments (gap for tall cheese)
    for (sx,sw,sy) in [(102,820,352),(102,300,642),(618,304,642)]:
        cv.rect(sx,sy,sw,15,C("a8c9dc")); cv.rect(sx,sy+15,sw,9,C("5d7f99"))
        for gx in range(sx+24,sx+sw-30,58): cv.rect(gx,sy+3,24,4,C("d6ecf6"),140)
    # background jars (muted, top shelf) with sleepy faces on two
    for (jx,jw,jh,jc) in [(122,62,118,C("6f9e5f")),(198,50,90,C("b85252")),(716,54,98,C("cf9450")),(786,60,124,C("7d5fb0"))]:
        cv.outline_rrect(jx,352-jh,jw,jh,10,jc,5)
        cv.rect(jx-3,352-jh-15,jw+6,17,C("cfdde6"))
        cv.rect(jx+8,352-jh+16,jw-16,26,C("ffffff"),70)
    for jx in (153,816):
        cv.arc(jx-13,300,9,0.1*math.pi,0.9*math.pi,4,INK)
        cv.arc(jx+13,300,9,0.1*math.pi,0.9*math.pi,4,INK)
    # sleepy soda cans filling the dead middle of the top shelf
    for (kx,kc) in [(352,C("2e8b9a")),(404,C("b85252")),(588,C("3f7f5f")),(640,C("c98a2e"))]:
        cv.outline_rrect(kx,262,42,90,8,kc,5)
        cv.rect(kx+3,262,36,10,C("cfdde6"))
        cv.rect(kx+6,292,30,20,C("ffffff"),80)
        cv.arc(kx+13,330,7,0.1*math.pi,0.9*math.pi,4,INK)
        cv.arc(kx+29,330,7,0.1*math.pi,0.9*math.pi,4,INK)
    # frost sparkles along the top shelf edge (cold fridge cue)
    for fx in range(130,900,64):
        cv.line(fx-6,346,fx+6,346,3,C("dff4ff"),190)
        cv.line(fx,340,fx,352,3,C("dff4ff"),190)
    # crisper drawer strip at very bottom
    cv.rrect(118,902,788,48,14,C("23405a"))
    cv.rect(432,920,160,11,C("8fb4c9"))
    # clock 3:00 (enlarged so the hour survives thumbnail size)
    cx,cy=854,152
    cv.outline_ellipse(cx,cy,60,60,C("f4f7f9"),7)
    for k in range(12):
        t=k*math.pi/6
        cv.line(cx+45*math.sin(t),cy-45*math.cos(t),cx+53*math.sin(t),cy-53*math.cos(t),5,INK)
    cv.line(cx,cy,cx,cy-40,9,INK); cv.line(cx,cy,cx+32,cy,11,INK)
    cv.circle(cx,cy,7,C("c94f4f"))
    # door handle on the right frame
    cv.rrect(948,408,14,220,7,C("a8c9dc"))
    cv.rect(940,428,12,16,C("5d7f99")); cv.rect(940,592,12,16,C("5d7f99"))

def disco_ball(cv,cx,cy,r):
    cv.line(cx,60,cx,cy-r,5,C("cfdde6"))
    # light beams first (behind ball drawn later by caller order: beams before characters)
    cv.outline_ellipse(cx,cy,r,r,C("b9d2e4"),6)
    # tile rows
    for fy in (-0.66,-0.33,0,0.33,0.66):
        yy=cy+fy*r; half=r*math.sqrt(1-fy*fy)
        cv.line(cx-half+4,yy,cx+half-4,yy,4,C("6f93ad"))
    for fx in (-0.66,-0.33,0,0.33,0.66):
        xx=cx+fx*r; half=r*math.sqrt(1-fx*fx)
        cv.line(xx,cy-half+4,xx,cy+half-4,4,C("6f93ad"))
    for (tx,ty,tc) in [(-0.45,-0.45,C("ffe66d")),(0.1,-0.6,C("ff6b9d")),(0.5,-0.1,C("4ecdc4")),
                       (-0.15,0.15,C("ffffff")),(0.35,0.5,C("ffe66d")),(-0.55,0.35,C("4ecdc4"))]:
        cv.circle(cx+tx*r,cy+ty*r,r*0.13,tc)
    cv.circle(cx-r*0.35,cy-r*0.4,r*0.16,C("ffffff"),200)
    # sparkles
    for (sx,sy,ss) in [(cx-r-34,cy-20,16),(cx+r+30,cy+26,13),(cx+r+6,cy-r-6,11)]:
        cv.line(sx-ss,sy,sx+ss,sy,5,C("fff3b0")); cv.line(sx,sy-ss,sx,sy+ss,5,C("fff3b0"))

def sweat(cv,x,y,s=1.0):
    cv.poly([(x,y-26*s),(x+15*s,y+8*s),(x-15*s,y+8*s)],C("7fd4e8"))
    cv.circle(x,y+8*s,15*s,C("7fd4e8"))
    cv.circle(x-5*s,y+4*s,4.5*s,C("ffffff"))

def party_hat(cv,x,y,col,s=1.0,tilt=0):
    cv.outline_poly([(x-30*s,y),(x+30*s,y),(x+tilt*s,y-72*s)],col,5*s)
    cv.circle(x+tilt*s,y-74*s,11*s,C("ffe66d"))
    cv.line(x-18*s,y-24*s,x+18*s,y-24*s,7*s,C("ffffff"),170)

def scene_final(cv):
    fridge_final(cv)
    cols_dot=[C("ff6b9d"),C("ffe66d"),C("4ecdc4"),C("ff9f45")]
    # disco beams (stronger; centre beam spotlights the cheese focal point)
    cv.poly([(512,226),(196,880),(420,880)],C("ff6b9d"),44)
    cv.poly([(512,226),(620,880),(848,880)],C("4ecdc4"),44)
    cv.poly([(512,226),(400,880),(640,880)],C("ffe66d"),52)
    # disco light dots scattered on the back wall
    for i,(dx,dy) in enumerate([(180,150),(268,96),(756,110),(700,210),(150,262),
                                 (880,268),(330,190),(668,150),(230,470),(806,452)]):
        cv.circle(dx,dy,9,cols_dot[i%4],120)
    # string lights sagging under top shelf
    cols=[C("ff6b9d"),C("ffe66d"),C("4ecdc4"),C("ff9f45")]
    for seg,(x0,x1) in enumerate([(120,512),(512,904)]):
        prev=None
        for i in range(25):
            t=i/24; x=x0+(x1-x0)*t; y=376+44*math.sin(math.pi*t)
            if prev: cv.line(prev[0],prev[1],x,y,3,C("12222f"))
            prev=(x,y)
            if i%2==0 and 0<i<24:
                cv.circle(x,y+11,9,cols[(i//2+seg)%4])
                cv.circle(x-3,y+8,3,C("ffffff"),200)
    # dance floor checker (trapezoid) bottom
    cv.poly([(150,806),(874,806),(922,902),(102,902)],C("1c2f42"))
    for row in range(3):
        y0=806+row*32; y1=y0+32
        lx0=150-(y0-806)*0.5; rx0=874+(y0-806)*0.5
        lx1=150-(y1-806)*0.5; rx1=874+(y1-806)*0.5
        for col_i in range(8):
            if (row+col_i)%2: continue
            t0,t1=col_i/8,(col_i+1)/8
            cv.poly([(lx0+(rx0-lx0)*t0,y0),(lx0+(rx0-lx0)*t1,y0),
                     (lx1+(rx1-lx1)*t1,y1),(lx1+(rx1-lx1)*t0,y1)],
                    C("e84393") if col_i%4<2 else C("2ec4b6"),105)
    cv.ellipse(512,838,320,46,C("ffe9a8"),64)  # spotlight pool
    # cold vapour rolling off the shelves/floor (opened-door fridge cue)
    for (vx,vy,vr) in [(210,884,120),(430,896,150),(700,890,140),(880,884,100),
                       (300,668,90),(760,664,90)]:
        cv.ellipse(vx,vy,vr,20,C("cfeaf5"),34)
        cv.ellipse(vx-30,vy-12,vr*0.6,14,C("e8f7ff"),30)
    # confetti + notes
    conf=[(176,470),(330,436),(668,452),(884,486),(250,700),(760,700),(420,222),(612,228),(150,600),(896,620)]
    for i,(x,y) in enumerate(conf):
        cv.line(x-11,y-7,x+11,y+7,7,cols[i%4])
    note(cv,300,300,0.95,C("ffe66d")); note(cv,700,286,0.85,C("ff6b9d")); note(cv,620,470,0.7,C("4ecdc4"))
    disco_ball(cv,512,166,76)
    # ---- milk DJ (left, on middle shelf) ----
    cv.ellipse(238,652,120,16,C("000000"),80)
    arm(cv,196,512,128,428,C("f7fbff"),16)          # arm up
    milk(cv,162,380,152,262)
    face(cv,238,548,0.84,look=(2,0),mouth="o")
    cv.arc(238,528,88,math.pi*1.04,math.pi*1.96,16,C("e84393"))
    cv.outline_rrect(142,506,34,58,12,C("e84393"),5)
    cv.outline_rrect(300,506,34,58,12,C("e84393"),5)
    sweat(cv,338,470,0.9)
    # turntable + scratching arm over it
    cv.outline_rrect(122,592,238,56,10,C("3d4166"),6)
    cv.ellipse(196,612,58,17,C("12121c")); cv.ellipse(196,612,24,8,C("e84393"))
    cv.arc(196,612,40,0.2,2.6,3,C("4a4e69"))
    cv.ellipse(312,612,36,12,C("12121c")); cv.ellipse(312,612,12,4,C("4ecdc4"))
    cv.line(348,596,322,614,6,C("cfdde6")); cv.circle(348,596,8,C("cfdde6"))
    arm(cv,310,578,262,610,C("f7fbff"),15)
    # ---- carrot dancer (right floor) ----
    cv.ellipse(848,872,86,20,C("000000"),80)
    arm(cv,822,600,748,512,C("f57c1f"),16); arm(cv,876,600,946,520,C("f57c1f"),16)
    leg(cv,830,756,800,856,C("f57c1f"),15); leg(cv,866,756,912,820,C("f57c1f"),15)
    carrot(cv,848,618,1.02)
    face(cv,848,580,0.8,look=(-2,0),mouth="wobble")
    party_hat(cv,848,512,C("ff6b9d"),0.8,tilt=-12)
    sweat(cv,922,548,0.85)
    # ---- pickle FOREGROUND right (drawn after carrot so it no longer
    # vanishes between cheese and carrot), bigger, brighter, drink in hand ----
    cv.ellipse(734,880,82,19,C("000000"),90)
    arm(cv,770,736,840,664,C("57b34a"),15)
    leg(cv,714,842,692,878,C("57b34a"),14); leg(cv,756,842,784,876,C("57b34a"),14)
    pickle(cv,734,756,0.98)
    cv.ellipse(716,700,13,52,C("8fd97a"),110)  # rim highlight
    face(cv,734,714,0.72,look=(0,0),mouth="flat")
    party_hat(cv,734,656,C("4ecdc4"),1.0,tilt=10)
    arm(cv,700,792,718,822,C("57b34a"),15)
    cv.outline_poly([(708,798),(762,798),(750,854),(720,854)],C("ff6b9d"),5)
    cv.line(746,798,770,754,7,C("ffe66d")); cv.circle(728,820,7,C("ffffff"),180)
    # ---- egg breakdancer (bottom left, oblivious grin) ----
    cv.ellipse(240,876,110,20,C("000000"),80)
    # spin motion arcs so the X-limbs read as breakdancing, not a spider
    cv.arc(242,772,138,math.pi*1.12,math.pi*1.62,8,C("ffe66d"))
    cv.arc(242,772,152,math.pi*1.2,math.pi*1.55,6,C("ff6b9d"))
    cv.arc(242,772,138,math.pi*1.42,math.pi*1.92,8,C("4ecdc4"))
    leg(cv,222,742,142,646,C("fff6e8"),15); leg(cv,268,742,356,660,C("fff6e8"),15)
    arm(cv,196,828,150,884,C("fff6e8"),14); arm(cv,288,828,338,882,C("fff6e8"),14)
    egg(cv,242,796,0.82)
    face(cv,242,806,0.68,look=(0,-2),mouth="grin",brows="cool")
    # backwards cap: instant breakdancer read
    cv.arc(242,752,48,math.pi*1.04,math.pi*1.96,19,C("e84393"))
    cv.line(200,736,146,722,15,C("e84393"))
    cv.circle(242,704,9,C("ffe66d"))
    # ---- BIG cheese center, caught mid-dance ----
    cv.ellipse(520,876,240,30,C("000000"),95)
    arm(cv,440,636,356,536,C("ffc93c"),20)
    arm(cv,636,600,726,470,C("ffc93c"),20)
    leg(cv,472,806,428,874,C("ffc93c"),19); leg(cv,584,806,634,872,C("ffc93c"),19)
    # dark drop-shadow wedge offset behind cheese: pops the focal point
    cv.poly([(344,814),(682,484),(682,814)],C("08141f"),150)
    pts=[(330,800),(668,470),(668,800)]
    cv.outline_poly(pts,C("ffc93c"),8)
    cv.line(668,470,668,800,30,C("f08c1e")); cv.line(668,470,668,800,7,INK)
    for yy in range(520,800,56): cv.line(656,yy,680,yy+18,6,C("c96a0e"))
    for (hx,hy,hr) in [(430,730,30),(560,600,22),(606,742,18),(486,770,15),(618,540,14),(392,776,13)]:
        cv.ellipse(hx,hy,hr,hr*0.82,C("e8a81c"))
        cv.ellipse(hx,hy+5,hr*0.76,hr*0.58,C("d99413"))
        cv.arc(hx,hy,hr,math.pi*1.05,math.pi*1.75,4,C("fff0b3"))
    face(cv,548,676,1.3,look=(0,2),mouth="o")
    # sunglasses pushed up
    cv.line(462,566,634,566,10,INK)
    cv.outline_rrect(468,542,64,46,14,C("1b2634"),5)
    cv.outline_rrect(566,542,64,46,14,C("1b2634"),5)
    cv.line(480,578,512,550,7,C("9fd8e8")); cv.line(578,578,610,550,7,C("9fd8e8"))
    sweat(cv,402,596,1.15); sweat(cv,700,430,0.9)
    # edge shade (thin borders only)
    for i in range(8):
        a=30-i*3
        cv.rect(82,60+i*6,860,6,C("000000"),a); cv.rect(82,958-i*6,860,6,C("000000"),a)
        cv.rect(82+i*6,60,6,904,C("000000"),a); cv.rect(936-i*6,60,6,904,C("000000"),a)


def main():
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    outdir = os.path.dirname(out) or "."
    os.makedirs(outdir, exist_ok=True)
    # Clean only the contents of the output directory, never the directory.
    for name in os.listdir(outdir):
        path = os.path.join(outdir, name)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)
    cv = Canvas()
    scene_final(cv)
    with open(out, "wb") as f:
        f.write(cv.png_bytes())

if __name__ == "__main__":
    main()
