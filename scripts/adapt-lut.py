#!/usr/bin/env python3
"""Адаптирует «жёсткий» LUT (часто сделанный под Log) к обычному видео Rec.709.

Смягчает тональную кривую, чтобы тени не проваливались, ослабляет цветовой сдвиг
и защищает кожу от покраснения. Результат: новый .cube рядом с исходным.

  python3 scripts/adapt-lut.py in.cube out.cube [--tone 0.7] [--chroma 1.0] [--skin 0.9]
      [--skin-width 30] [--skin-shift 0.3]

Начни с параметров по умолчанию. Кожа всё ещё красная: --skin 1 --skin-width 55 --skin-shift 0.12.
Тени слишком тёмные: уменьши --tone. Слишком бледно: увеличь --chroma.
"""
import argparse
import numpy as np
def load(p):
    v=[l.split() for l in open(p) if l.strip() and l.strip()[0] in '0123456789.-']
    a=np.array(v,float); N=round(len(a)**(1/3)); return a.reshape(N,N,N,3),N  # [b][g][r]
def save(p,a,title):
    N=a.shape[0]
    with open(p,'w') as f:
        f.write(f'TITLE "{title}"\nLUT_3D_SIZE {N}\n')
        for v in a.reshape(-1,3): f.write(f'{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n')
def Y(c): return c[...,0]*0.2126+c[...,1]*0.7152+c[...,2]*0.0722
def adapt(src,tone,chroma,skin,strength,out,title,HW=30,SK=0.3):
    L,N=load(src); g=np.linspace(0,1,N)
    b,gg,r=np.meshgrid(g,g,g,indexing='ij'); I=np.stack([r,gg,b],-1)
    Yi,Yo=Y(I),Y(L)
    Yt=Yi+tone*(Yo-Yi)                       # мягче кривая: тени не проваливаются
    O=Yt[...,None]+(L-Yo[...,None])*chroma   # цветовой характер, ослабленный
    # защита кожи: тон 0..50°, насыщенность 0.15..0.6
    mx=I.max(-1);mn=I.min(-1);s=np.where(mx>0,(mx-mn)/np.maximum(mx,1e-6),0)
    h=np.zeros_like(mx)
    d=np.maximum(mx-mn,1e-6)
    h=np.where(mx==I[...,0],((I[...,1]-I[...,2])/d)%6,np.where(mx==I[...,1],(I[...,2]-I[...,0])/d+2,(I[...,0]-I[...,1])/d+4))*60
    hh=np.where(h>300,h-360,h); hw=np.clip(1-np.abs(hh-20)/HW,0,1); sw=np.clip((s-0.08)/0.1,0,1)*np.clip((0.75-s)/0.2,0,1)
    w=(hw*sw*skin)[...,None]
    Ys=(Yi+0.3*(Yo-Yi))[...,None]
    skinO=Ys+(I-Yi[...,None])*1.08 + (L-Yo[...,None]-(I-Yi[...,None]))*SK  # кожа: свой цвет + немного тепла
    O=O*(1-w)+skinO*w
    Yx=Y(O)[...,None]; O=Yx+(O-Yx)*1.1
    O=I+(O-I)*strength
    save(out,np.clip(O,0,1),title)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--tone", type=float, default=0.7, help="доля контраста исходного LUT, 0..1")
    ap.add_argument("--chroma", type=float, default=1.0, help="доля цветового сдвига, 0..1+")
    ap.add_argument("--skin", type=float, default=0.9, help="сила защиты кожи, 0..1")
    ap.add_argument("--skin-width", type=float, default=30, help="ширина зоны оттенков кожи, градусы")
    ap.add_argument("--skin-shift", type=float, default=0.3, help="сколько тепла LUT оставить на коже, 0..1")
    ap.add_argument("--strength", type=float, default=1.0, help="общая сила, 0..1")
    a = ap.parse_args()
    adapt(a.src, a.tone, a.chroma, a.skin, a.strength, a.out, "Adapted to Rec709", HW=a.skin_width, SK=a.skin_shift)
    print("Готово:", a.out)
