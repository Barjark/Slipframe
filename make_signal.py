"""Build the layered artwork for the moving demo input."""
from pathlib import Path
import cv2 as cv
import numpy as np

assets = Path(__file__).parent / "assets"
assets.mkdir(exist_ok=True)
rng = np.random.default_rng(38)
W, H = 1920, 1080
Y, X = np.mgrid[:H,:W].astype('f')
def noise(w, h):
    return cv.resize(rng.standard_normal((h,w)).astype('f'),(W,H),interpolation=cv.INTER_CUBIC)
def save(file, rgb):
    cv.imwrite(str(assets/file),cv.cvtColor(np.clip(rgb,0,255).astype('uint8'),cv.COLOR_RGB2BGR))

r = np.hypot(X-960,Y-470)
sky = np.zeros((H,W,3),'f') + [9,10,16]
mist = sum(noise(5*2**i,8*2**i)*.75**i for i in range(8))
sky += (np.exp(-abs(r-315)/230)*.54+np.exp(-abs(Y-727)/138)*.88)[...,None]*[158,40,13]
sky += np.maximum(0,(Y-70)/640 + mist*.14)[...,None]*[29,16,24]
for _ in range(3300):
    x,y=rng.integers([W,H])
    a = rng.exponential(48)
    sky[y,x]+=a
    if a>135:
        cv.circle(sky,(x,y),1,(a*.68,a*.64,a*.68))
        if a>225:
            sky[max(y-5,0):y+6,x]+=70
            sky[y,max(x-5,0):x+6]+=70
sky += rng.normal(0,4,(H,W,1))
save("sky.png",sky)
# Scanned, displaced disc
texture = sum(noise(9*2**i,14*2**i)*.83**i for i in range(8))
disc = np.zeros_like(sky)+[255,92,42]
disc += (np.clip((470-Y)/310,-1,1))[...,None]*[6,69,34]
disc += (texture*6+rng.normal(0,10,(H,W))-10*(Y%5==1))[...,None]*[.6,1,.65]
disc[r>309]=0
for _ in range(92):
    y = rng.integers(210,743)
    h = rng.integers(1,9)
    offset = int(rng.normal(0,46) if y<455 else rng.normal(0,98))
    disc[y:y+h] = np.roll(disc[y:y+h],offset,axis=1)
    if abs(offset)>35:
        x = rng.integers(392,1220)
        disc[y:y+2,x:x+rng.integers(75,363)] += [55,15,4]
save("sun.png",disc)

# A stack of ridgelines lit from the valley, with scree textured by correlated noise.
rock = np.zeros_like(sky)
for layer,(y0,dip,rough,seed) in enumerate([(480,215,55,0),(512,239,94,5),(603,246,105,6),(745,218,122,4),(905,176,93,0)]):
    idx = np.arange(W)
    distance = abs(idx-960)/960
    ridge = y0+dip*(1-distance**1.25)
    for i in range(11):
        n = 9*2**i
        ridge += rough*.61**i*np.interp(idx,np.linspace(0,W,n),rng.standard_normal(n))*(.36+distance*.78)
    ridge += 40*np.sin(idx*.009+seed)
    depth = Y-ridge
    # Draw sloping, broken facets along the light-facing edge
    sx = (X+depth*.45*np.sign(X-960)+noise(42,32)*7).astype('f')
    heights = np.interp(sx.clip(0,W-1),idx,ridge)
    light = np.gradient(cv.GaussianBlur(heights,(7,7),2),axis=1)*np.sign(960-X)
    light += noise(220,100)*.53+noise(870,360)*.55
    light = np.maximum(0,light-.27)
    falloff = np.exp(-np.maximum(depth,0)/[44,65,108,66,95][layer])
    base = np.array([[101,44,47],[58,33,43],[26,22,32],[14,14,22],[6,8,14]])[layer]
    dust = np.maximum(light,0)*falloff*(rng.random(r.shape)>.25)
    color = base+ dust[...,None]*np.array([[52,31,20],[60,33,22],[92,47,31],[66,51,50],[30,27,34]])[layer]
    color += falloff[...,None]*[16,6,6]
    color += (rng.normal(0,5,r.shape)+mist*2)[...,None]
    rock[depth>=0] = color[depth>=0]
rock[Y>np.maximum(789,1010-abs(X-960)*.46)] *= .83
rock[np.any(rock,axis=2)] = rock[np.any(rock,axis=2)].clip(1,255)
save("range.png",rock)
