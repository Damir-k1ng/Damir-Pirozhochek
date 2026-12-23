#!/usr/bin/env python3
# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Damir-Pirozhochek
# SPDX-License-Identifier: MIT
"""Адаптирует «жёсткий» LUT (часто сделанный под Log) к обычному видео Rec.709.

Что делает:
- смягчает контраст LUT (--tone), чтобы тени не проваливались в чёрное;
- оставляет его цветовой характер (--chroma), но почти не красит почти серые
  светлые и тёмные (белая футболка, толстовка, фон) (--neutral);
- кожу собирает заново: исходная яркость (x --skin-luma), тёплый оттенок --skin-hue
  градусов и насыщенность x --skin-sat. Зона кожи берётся по входному цвету,
  включая розово-фиолетовый свет сцены (оттенки -45..45).

  python3 scripts/adapt-lut.py in.cube out.cube

Проверяй не на маленьком превью, а на крупных кадрах лица из готового ролика
по всей длине: замерь оттенок и яркость кожи до и после.
"""
import argparse
import colorsys
import numpy as np

__author__ = "Damir Kabdulla"

def load(p):
    v=[l.split() for l in open(p) if l.strip() and l.strip()[0] in '0123456789.-']
    a=np.array(v,float); N=round(len(a)**(1/3)); return a.reshape(N,N,N,3),N
def save(p,a,title):
    with open(p,'w') as f:
        f.write(f'TITLE "{title}"\nLUT_3D_SIZE {a.shape[0]}\n')
        for v in a.reshape(-1,3): f.write(f'{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n')
W=np.array([0.2126,0.7152,0.0722])
def sm(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def adapt(src,out,tone=0.5,chroma=0.8,neutral=0.35,skin_hue=17,skin_sat=1.25,skin_luma=1.06,skin_w=1.0):
    L,N=load(src); g=np.linspace(0,1,N)
    b,gg,r=np.meshgrid(g,g,g,indexing='ij'); I=np.stack([r,gg,b],-1)
    Yi=I@W; Yo=L@W
    Yt=Yi+tone*(Yo-Yi)
    C=L-Yo[...,None]
    # почти серые светлые и тёмные (футболка, толстовка, фон): цвет LUT слабее
    mx=I.max(-1);mn=I.min(-1);sat=(mx-mn)/np.maximum(mx,1e-6)
    lowsat=1-sm(sat,0.12,0.3)
    ck=chroma*(1-lowsat*(1-neutral))
    O=Yt[...,None]+C*ck[...,None]
    # кожа: по входу, оттенок -45..45 (с учётом фиолетового света), насыщенность 0.08..0.55
    h=np.zeros(mx.shape); flat=I.reshape(-1,3); hs=np.array([colorsys.rgb_to_hsv(*p)[0]*360 for p in flat]).reshape(mx.shape)
    hh=np.where(hs>180,hs-360,hs)
    w=sm(45-np.abs(hh),0,20)*sm(sat,0.06,0.12)*(1-sm(sat,0.5,0.65))*sm(Yi,0.06,0.15)*(1-sm(Yi,0.75,0.9))*skin_w
    S=np.zeros_like(I)
    for idx,p in enumerate(flat):
        hv,sv,vv=colorsys.rgb_to_hsv(*p)
        S.reshape(-1,3)[idx]=colorsys.hsv_to_rgb((skin_hue/360)%1,min(1,sv*skin_sat),vv)
    S=S*(np.maximum(Yi*skin_luma,1e-6)/np.maximum(S@W,1e-6))[...,None]
    O=O*(1-w[...,None])+S*w[...,None]
    save(out,np.clip(O,0,1),'Adapted to Rec709')
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--tone", type=float, default=0.5, help="доля контраста исходного LUT, 0..1")
    ap.add_argument("--chroma", type=float, default=0.8, help="доля цветового сдвига LUT")
    ap.add_argument("--neutral", type=float, default=0.35, help="сколько цвета LUT оставить на почти серых, 0..1")
    ap.add_argument("--skin-hue", type=float, default=17, help="оттенок кожи на выходе, градусы (12 розовее, 22 желтее)")
    ap.add_argument("--skin-sat", type=float, default=1.25, help="насыщенность кожи относительно входа")
    ap.add_argument("--skin-luma", type=float, default=1.06, help="яркость кожи относительно входа")
    ap.add_argument("--skin", type=float, default=1.0, help="сила замены кожи, 0..1")
    a = ap.parse_args()
    adapt(a.src, a.out, tone=a.tone, chroma=a.chroma, neutral=a.neutral, skin_hue=a.skin_hue,
          skin_sat=a.skin_sat, skin_luma=a.skin_luma, skin_w=a.skin)
    print("Готово:", a.out)
