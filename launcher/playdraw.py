"""playdraw.py: the picture of the page "Drive": sky, ground, ramps and cones, tire marks, smoke, and an outdoor light for the car's paint.
Drawn through the two hooks of view3d (before / after the car). The car stays where view3d draws it (its own space); the world is drawn with
its own camera matrix, so both lie in the same picture. Needs the view's OpenGL context to be current."""
import ctypes, math
import numpy as np
import view3d as V          # first: it sets up PyOpenGL
from OpenGL import GL as g
import playworld as W

SUN_DAY = np.array([-.38, .74, .55])/np.linalg.norm([-.38, .74, .55])       # towards the sun, world
SUN_NIGHT = np.array([.3, .8, -.5])/np.linalg.norm([.3, .8, -.5])           # towards the moon
AREA_MAP = 4096                                                             # size of the shadow map of what stands still

# sky in the direction d (world); used by the sky itself, the ground's haze and the paint's reflections
_SKY = """
float hash(vec2 p){ return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),f.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y); }
vec3 sky(vec3 d, float night){
  float y = max(d.y,0.);
  vec3 day = mix(vec3(.55,.66,.80), vec3(.13,.26,.52), pow(y,.55));
  vec2 q = d.xz/(d.y+.18)*1.6;
  float cloud = smoothstep(.52,.9, noise(q)*.62+noise(q*2.7)*.26+noise(q*6.1)*.12)*smoothstep(0.,.18,d.y);
  day = mix(day, vec3(.92,.94,.96), cloud*.75);
  vec3 dark = mix(vec3(.030,.037,.060), vec3(.004,.006,.016), pow(y,.5));
  vec2 s = d.xz/(y+.35)*90.; float star = step(.9965, hash(floor(s)))*smoothstep(.5,.0,length(fract(s)-.5))*smoothstep(.02,.2,d.y);
  dark += vec3(.8,.85,1.)*star;
  return mix(day, dark, night);
}
"""

_VS_FULL = """#version 330 core
out vec2 T; void main(){ vec2 q = vec2((gl_VertexID<<1)&2, gl_VertexID&2); T = q*2.-1.; gl_Position = vec4(T,0,1); }"""
_FS_SKY = """#version 330 core
in vec2 T; out vec4 O; uniform mat4 u_inv; uniform vec3 u_eye, u_sunD; uniform float u_night;
""" + _SKY + """
void main(){ vec4 p = u_inv*vec4(T,.5,1); vec3 d = normalize(p.xyz/p.w-u_eye);
  vec3 c = sky(d,u_night);
  float a = max(dot(d,u_sunD),0.);
  c += mix(vec3(1.,.93,.78)*(pow(a,900.)*3.+pow(a,12.)*.10), vec3(.75,.8,.9)*(smoothstep(.9996,.9998,a)+pow(a,60.)*.05), u_night);
  if(d.y<0.) c = mix(c, mix(vec3(.30,.34,.36), vec3(.015,.018,.025), u_night), smoothstep(0.,.08,-d.y));
  O = vec4(c+(hash(gl_FragCoord.xy)-.5)/255., 1); }"""

_VS_WORLD = """#version 330 core
layout(location=0) in vec3 a_p; layout(location=1) in vec3 a_n; layout(location=2) in float a_m;
uniform mat4 u_vp, u_model; uniform int u_ground; out vec3 P, N; flat out int M;
void main(){ vec3 p = a_p; vec3 n = a_n;
  if(u_ground==1){ vec2 q = vec2(gl_VertexID&1, gl_VertexID>>1)*2.-1.; p = vec3(q.x*700., 0., q.y*700.); n = vec3(0,1,0); }
  vec4 w = u_model*vec4(p,1); P = w.xyz; N = mat3(u_model)*n; M = int(a_m+.5); gl_Position = u_vp*w; }"""

_FS_WORLD = """#version 330 core
in vec3 P, N; flat in int M; out vec4 O;
uniform sampler2DShadow u_car, u_area; uniform sampler2D u_near, u_wide;
uniform mat4 u_toCar, u_carSun, u_areaM; uniform vec3 u_eye, u_sunD; uniform vec4 u_place; uniform vec2 u_half;
uniform float u_night, u_air, u_brake, u_back, u_beam; uniform int u_ground, u_cones;
uniform vec4 u_cone[24], u_lamp[16], u_head[2], u_tail[2], u_road; uniform vec4 u_headDir, u_headColor; uniform int u_lamps;
""" + _SKY + """
float line(float d, float w){ float f = fwidth(d)+1e-4; return 1.-smoothstep(w-f, w+f, abs(d)); }
float road(vec2 p){ vec2 q = abs(p-u_road.xy)-u_road.zw+42.; return abs(length(max(q,0.))+min(max(q.x,q.y),0.)-42.); }
vec3 ground(vec2 p){
  float grain = noise(p*9.)*.5+noise(p*31.)*.5, big = noise(p*.11);
  vec3 grass = mix(vec3(.075,.115,.045), vec3(.12,.16,.06), noise(p*.35)*.7+grain*.3);
  float lot = step(-72.,p.x)*step(p.x,62.)*step(-206.,p.y)*step(p.y,86.);
  float inside = step(-170.,p.x)*step(p.x,170.)*step(-250.,p.y)*step(p.y,110.);
  float rd = road(p);
  vec3 tar = vec3(.105,.107,.112)+(grain-.5)*.045+(big-.5)*.022;
  vec3 c = mix(grass, tar, lot);
  c = mix(c, vec3(.23,.22,.20)+(grain-.5)*.06, (1.-lot)*(1.-smoothstep(7.8,9.4,rd))*inside);     // gravel beside the road
  float on = 1.-smoothstep(7.0-fwidth(rd), 7.0+fwidth(rd), rd);
  c = mix(c, tar*.86, on);
  vec3 white = vec3(.62,.63,.60), yellow = vec3(.66,.47,.06);
  c = mix(c, white, line(rd-6.4,.09));
  float along = (abs(p.x-u_road.x)/u_road.z > abs(p.y-u_road.y)/u_road.w) ? p.y : p.x;
  c = mix(c, yellow, line(rd,.09)*step(fract(along/9.),.55));
  // the straight ahead: a start line and a mark every ten metres
  if(lot>.5){
    float start = line(p.y-36.5,.16)*step(abs(p.x),5.);
    c = mix(c, white, start);
    float tick = line(mod(p.y+5.,10.)-5.,.07)*step(abs(abs(p.x)-5.3),.55)*step(p.y,31.)*step(-180.,p.y);
    c = mix(c, white, tick);
    c = mix(c, white, line(abs(p.x)-6.,.05)*step(p.y,40.)*step(-184.,p.y)*.6);
    float bay = step(22.,p.x)*step(p.x,34.)*step(34.,p.y)*step(p.y,64.);
    c = mix(c, white, bay*max(line(mod(p.y-34.,3.)-1.5-1.5,.06)+line(mod(p.y-34.,3.),.06), line(p.x-28.,.06)));
    float rough = step(36.,p.x)*step(p.x,50.)*step(-150.,p.y)*step(p.y,-40.);
    c = mix(c, vec3(.16,.14,.12)+(noise(p*3.)-.5)*.09, rough);
    c = mix(c, yellow, rough*(line(p.x-36.3,.15)+line(p.x-49.7,.15)));
  }
  return c;
}
float shade(sampler2DShadow map, vec4 q, float soft, float bias){
  vec3 s = q.xyz/q.w*.5+.5;
  if(any(lessThan(s.xy,vec2(0)))||any(greaterThan(s.xy,vec2(1)))||s.z>1.) return 1.;
  float a = hash(gl_FragCoord.xy)*6.2832, v = 0.;
  for(int i=0;i<12;i++){ float r = sqrt((float(i)+.5)/12.)*soft, t = float(i)*2.39996+a; v += texture(map, vec3(s.xy+r*vec2(cos(t),sin(t)), s.z-bias)); }
  return v/12.;
}
void main(){
  vec3 n = normalize(N); vec3 V = normalize(u_eye-P);
  vec3 base; float gloss = 0., glow = 0.;
  if(u_ground==1) base = ground(P.xz);
  else if(M==0){ base = vec3(.34,.33,.31)+(noise(P.xz*4.+P.y*7.)-.5)*.07; }
  else if(M==1){ base = vec3(.17,.18,.20); gloss = .3; }
  else if(M==2){ base = vec3(.16,.165,.17)+(noise(P.xz*8.)-.5)*.04; base = mix(base, vec3(.8,.55,.03), step(.55,fract((P.x+P.z*.0)*.9+P.y*2.2))*step(.02,P.y)*step(1.1,P.y)); }
  else if(M==3){ base = mix(vec3(.70,.10,.05), vec3(.75), step(.5,fract((P.x+P.z)*.9))); gloss = .2; }
  else if(M==4){ base = vec3(.09,.095,.11); gloss = .3; }
  else if(M==5){ base = vec3(.8,.78,.7); glow = u_night*2.2; }
  else if(M==6){ base = vec3(.95,.24,.015); gloss = .25; }
  else if(M==7){ base = vec3(.82,.83,.84); gloss = .25; }
  else if(M==8){ base = vec3(.025,.025,.028); }
  else if(M==9){ base = vec3(.10,.062,.035); }
  else if(M==10){ base = vec3(.055,.11,.038)*(.8+.4*noise(P.xz*2.+P.y*3.)); }
  else { base = vec3(.15,.155,.16)+(noise(P.xz*6.)-.5)*.04; base = mix(base, vec3(.62,.63,.60), line(mod(P.y,.7)-.35,.025)*.6); }
  // sun or moon, with the shadows of what stands still and of the car
  float nl = max(dot(n,u_sunD),0.);
  float lit = shade(u_area, u_areaM*vec4(P+n*.06,1), 1.4/4096., .0009);
  vec4 car = u_toCar*vec4(P+n*.02,1);
  float cs = shade(u_car, u_carSun*car, .006, .002);
  float near = 0.;
  if(u_ground==1 || M==2 || M==11){                                          // the dark spot right under the car
    vec2 d = car.xz-u_place.xz; vec2 q = d/u_half*.5+.5;
    float h = car.y-u_place.y;
    if(all(greaterThan(q,vec2(0)))&&all(lessThan(q,vec2(1))) && h<.9 && h>-.5){
      float a = texture(u_near,q).r, b = texture(u_wide,q).r;
      near = (1.-(1.-clamp(a*1.05,0.,.96))*(1.-clamp(b*.9,0.,.8)))*(1.-u_air); } }
  vec3 sunc = mix(vec3(1.02,.95,.84), vec3(.05,.065,.11), u_night);
  vec3 amb = mix(mix(vec3(.17,.16,.14), vec3(.36,.42,.52), n.y*.5+.5), mix(vec3(.008,.009,.012), vec3(.020,.026,.042), n.y*.5+.5), u_night);
  vec3 c = base*(amb*(1.-near*.85) + sunc*nl*lit*cs*(1.-near*.7));
  for(int i=0;i<u_cones;i++){ float d = length(P.xz-u_cone[i].xz); if(u_ground==1) c *= 1.-.5*(1.-smoothstep(.1,.42,d))*u_cone[i].w; }
  if(u_night>0.){
    vec3 light = vec3(0);
    for(int i=0;i<u_lamps;i++){ vec3 L = u_lamp[i].xyz-P; float d2 = dot(L,L);
      light += vec3(1.,.82,.55)*max(dot(n,L)/sqrt(d2),0.)*(46./(d2+40.))*smoothstep(-.1,.55,L.y/sqrt(d2)); }
    for(int i=0;i<2;i++){                                                   // the car's front lamps
      vec3 L = P-u_head[i].xyz; float d = length(L); vec3 l = L/max(d,.01);
      float cone = smoothstep(.86,.985, dot(l,u_headDir.xyz));
      float low = mix(smoothstep(.06,-.02, l.y), 1., step(1.5,u_beam));
      light += u_headColor.rgb*u_head[i].w*cone*low*(u_beam*240./(d*d+90.))*(max(dot(n,-l),0.)+.34);
      vec3 R = P-u_tail[i].xyz; float r = dot(R,R);
      light += vec3(1.,.05,.02)*u_tail[i].w*(u_brake*.9+.22)/(1.+r*1.8);
      light += vec3(.8,.85,.9)*u_tail[i].w*u_back*.7/(1.+r*.9);
    }
    c += base*light*u_night*(1.-near);
  }
  c += base*glow;
  if(gloss>0.){ vec3 R = reflect(-V,n); c += sky(R,u_night)*gloss*(.06+.5*pow(1.-max(dot(n,V),0.),4.)); }
  c = pow(clamp(c*(2.51*c+.03)/(c*(2.43*c+.59)+.14), 0., 1.), vec3(1./2.2));
  float far = length(P-u_eye);
  vec3 haze = sky(normalize(vec3(-V.x,.012,-V.z)), u_night);
  c = mix(c, haze, smoothstep(90.,520.,far)*.92);
  O = vec4(c+(hash(gl_FragCoord.xy)-.5)/255., 1);
}"""

_FS_NONE = "#version 330 core\nvoid main(){}"

_VS_FLAT = """#version 330 core
layout(location=0) in vec3 a_p; layout(location=1) in vec2 a_t; layout(location=2) in float a_a;
uniform mat4 u_vp; out vec2 T; out float A; void main(){ T = a_t; A = a_a; gl_Position = u_vp*vec4(a_p,1); }"""
_FS_FLAT = """#version 330 core
in vec2 T; in float A; out vec4 O; uniform vec3 u_color; uniform int u_round;
void main(){ float a = A; if(u_round==1) a *= smoothstep(1.,.15,length(T)); else a *= smoothstep(1.,.55,abs(T.x));
  if(a<.004) discard; O = vec4(u_color,a); }"""


# ---------------------------------------------------------------- outdoor light for the car (view3d's own shader, with another surrounding)
_OUTDOOR = """
uniform mat3 u_rot; uniform float u_dark; uniform vec3 u_wsun;
vec3 env(vec3 dc, float r){
  vec3 d = u_rot*dc; float k = 1./(1.+r*1.6), s = .03+r*.9;
  vec3 up = mix(vec3(.50,.60,.76), vec3(.12,.24,.50), pow(max(d.y,0.),.55));
  vec3 night = mix(vec3(.035,.042,.066), vec3(.006,.008,.02), pow(max(d.y,0.),.5));
  float a = atan(d.x,d.z);
  float cloud = smoothstep(-.2,.9, sin(a*3.+1.7)*.5+sin(a*7.-d.y*9.)*.35+sin(d.y*17.+a*2.)*.25)*smoothstep(.05,.2,d.y)*smoothstep(.75,.35,d.y);
  up = mix(up, vec3(1.02,1.03,1.05), cloud*.6*(1.-r*.6));
  vec3 sk = mix(up, night, u_dark);
  float trees = .045+.03*sin(a*23.)+.02*sin(a*61.+2.);
  vec3 floor_ = mix(vec3(.085,.082,.075), vec3(.004,.005,.007), u_dark);
  vec3 wood = mix(vec3(.045,.062,.038), vec3(.006,.008,.012), u_dark);
  vec3 c = mix(floor_, sk, smoothstep(-.02-s,.02+s,d.y));
  c = mix(c, wood, (1.-smoothstep(trees-.01-s*.5, trees+.01+s*.5, d.y))*smoothstep(-.03-s*.5,.0+s*.5,d.y));
  float sd = max(dot(d,u_wsun),0.);
  c += mix(vec3(1.,.94,.82)*(pow(sd,mix(700.,5.,sqrt(r)))*mix(9.,.6,sqrt(r))), vec3(.5,.55,.7)*pow(sd,mix(500.,6.,sqrt(r)))*1.2, u_dark);
  c += mix(vec3(.55,.57,.60), vec3(0), u_dark)*k*exp(-pow((d.y-.13)/(.05+s*.5),2.))*.45;
  c += mix(vec3(1.), vec3(0), u_dark)*k*smoothstep(.55-s,.8+s,d.y)*smoothstep(.25-s,.6+s,sin(a*2.+.6))*.7;
  float lamp = smoothstep(.80-s,1.,sin(a*8.))*exp(-pow((d.y-.24)/(.03+s*.3),2.));
  c += vec3(1.,.8,.5)*lamp*3.*u_dark*k;
  return c;
}
vec3 soft(vec3 nc){
  vec3 n = u_rot*nc;
  vec3 day = mix(vec3(.17,.155,.135), vec3(.55,.62,.76), n.y*.5+.5);
  vec3 night = mix(vec3(.10,.09,.085), vec3(.22,.24,.32), n.y*.5+.5);
  return mix(day, night, u_dark);
}
"""

_NIGHT_OLD = """  if(u_night>0.){ c *= mix(vec3(1.),vec3(.055,.065,.095),u_night);
    if(lamp.a>.2 && lamp.a<.5){ vec3 g = lamp.rgb*lamp.rgb; c += (g*2.6+vec3(.9)*max(g.r,max(g.g,g.b))*pow(facing,3.))*u_night; alpha = max(alpha,.9); } }"""
_NIGHT_NEW = """  c *= mix(vec3(1.),vec3(.23,.25,.33),u_night);
  if(lamp.a>.2 && lamp.a<.5){ vec3 g = lamp.rgb*lamp.rgb; float k = .55+.45*u_night; c += (g*2.6+vec3(.9)*max(g.r,max(g.g,g.b))*pow(facing,3.))*k; alpha = max(alpha,.9); }"""
_MARK_OLD = "if((u_mark==1 || u_night>0.) && u_first>=0)"
_MARK_NEW = "if(u_first>=0)"


def car_source():
    """view3d's fragment shader with the outdoors around the car and lamps that also shine by day; None when view3d's text no longer fits."""
    fs = V._FS
    env = V._ENV
    if any(x not in fs for x in (env, _NIGHT_OLD, _MARK_OLD)) or "vec3 env(vec3 d, float r){" not in env or "vec3 soft(vec3 n){" not in env:
        return None
    mine = env.replace("vec3 env(vec3 d, float r){", "vec3 env_studio(vec3 d, float r){").replace("vec3 soft(vec3 n){", "vec3 soft_studio(vec3 n){")
    return fs.replace(env, mine+_OUTDOOR).replace(_NIGHT_OLD, _NIGHT_NEW).replace(_MARK_OLD, _MARK_NEW)


# ---------------------------------------------------------------- numbers
def look_at(eye, target, up=(0., 1., 0.)):
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    z = eye-target
    z /= max(np.linalg.norm(z), 1e-9)
    x = np.cross(up, z)
    x /= max(np.linalg.norm(x), 1e-9)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = x, np.cross(z, x), z
    m[:3, 3] = -m[:3, :3]@eye
    return m


def perspective(fov, aspect, near, far):
    t = math.tan(math.radians(fov)/2)
    m = np.zeros((4, 4))
    m[0, 0], m[1, 1], m[2, 2], m[2, 3], m[3, 2] = 1/(t*aspect), 1/t, -(far+near)/(far-near), -2*far*near/(far-near), -1
    return m


def ortho_over(sun, lo, hi):
    """Looks from the sun at the box lo..hi."""
    side = np.cross((0., 0., 1.) if abs(sun[2]) < .9 else (1., 0., 0.), sun)
    side /= np.linalg.norm(side)
    return V.CarView._ortho(side, np.cross(sun, side), sun, np.asarray(lo, float), np.asarray(hi, float))[0]


class _Buffer:
    """A list of points on the card: sizes = floats of each attribute."""
    def __init__(self, sizes, data=None, most=0):
        self.sizes, self.step = sizes, sum(sizes)*4
        self.vao, self.buf = int(g.glGenVertexArrays(1)), int(g.glGenBuffers(1))
        g.glBindVertexArray(self.vao)
        g.glBindBuffer(g.GL_ARRAY_BUFFER, self.buf)
        if data is not None:
            g.glBufferData(g.GL_ARRAY_BUFFER, data.nbytes, data, g.GL_STATIC_DRAW)
        else:
            g.glBufferData(g.GL_ARRAY_BUFFER, most*self.step, None, g.GL_DYNAMIC_DRAW)
        at = 0
        for i, n in enumerate(sizes):
            g.glEnableVertexAttribArray(i)
            g.glVertexAttribPointer(i, n, g.GL_FLOAT, False, self.step, ctypes.c_void_p(at))
            at += n*4
        g.glBindVertexArray(0)
        self.count = 0 if data is None else len(data)

    def put(self, data, first=0):
        g.glBindBuffer(g.GL_ARRAY_BUFFER, self.buf)
        g.glBufferSubData(g.GL_ARRAY_BUFFER, first*self.step, data.nbytes, data)

    def draw(self, count=None):
        n = self.count if count is None else count
        if n:
            g.glBindVertexArray(self.vao)
            g.glDrawArrays(g.GL_TRIANGLES, 0, n)

    def free(self):
        g.glDeleteVertexArrays(1, [self.vao])
        g.glDeleteBuffers(1, [self.buf])


MARKS, SMOKE = 6000, 220        # pieces of tire mark kept, puffs of smoke at most


class Painter:
    """Everything of the Drive page on the graphics card."""
    def __init__(self, world):
        self.world = world
        self.sky = V._Prog(_VS_FULL, _FS_SKY)
        self.land = V._Prog(_VS_WORLD, _FS_WORLD)
        self.depth = V._Prog(_VS_WORLD, _FS_NONE)
        self.flat = V._Prog(_VS_FLAT, _FS_FLAT)
        src = car_source()
        self.car = None
        if src:
            try:
                self.car = V._Prog(V._VS, src)
                self.car.use(u_state=V.U_STATE, u_tex=V.U_TEX, u_normal=V.U_NORMAL, u_sun=V.U_SUN, u_sides=V.U_SIDES, u_pics=V.U_PICS, u_marks=V.U_MARKS)
            except Exception as e:                      # the studio light stays
                print("playdraw:", repr(e))
        self.solid = _Buffer((3, 3, 1), W.shapes(world))
        self.cone = _Buffer((3, 3, 1), W.cone_shape())
        self.marks = _Buffer((3, 2, 1), most=MARKS*6)
        self.mark_at, self.mark_used = 0, 0
        self.smoke = _Buffer((3, 2, 1), most=SMOKE*6)
        self.empty = int(g.glGenVertexArrays(1))
        self.land.use(u_car=V.U_SUN, u_area=8, u_near=0, u_wide=1)
        self.original = None
        self._area_map()

    def _area_map(self):
        """The shadows of everything that stands still, once."""
        x0, x1, z0, z1 = W.EDGE
        self.area_m = ortho_over(SUN_DAY, (x0-4, -1, z0-4), (x1+4, 8, z1+4))
        self.area_night = ortho_over(SUN_NIGHT, (x0-4, -1, z0-4), (x1+4, 8, z1+4))
        self.area = [self._shadow_map(self.area_m), self._shadow_map(self.area_night)]

    def _shadow_map(self, vp):
        g.glActiveTexture(g.GL_TEXTURE0+8)
        tex = V._Renderer._depth_texture(AREA_MAP)
        for k, v in ((g.GL_TEXTURE_COMPARE_MODE, g.GL_COMPARE_REF_TO_TEXTURE), (g.GL_TEXTURE_COMPARE_FUNC, g.GL_LEQUAL),
                     (g.GL_TEXTURE_MIN_FILTER, g.GL_LINEAR), (g.GL_TEXTURE_MAG_FILTER, g.GL_LINEAR)):
            g.glTexParameteri(g.GL_TEXTURE_2D, k, v)
        fbo = int(g.glGenFramebuffers(1))
        g.glBindFramebuffer(g.GL_FRAMEBUFFER, fbo)
        g.glFramebufferTexture2D(g.GL_FRAMEBUFFER, g.GL_DEPTH_ATTACHMENT, g.GL_TEXTURE_2D, tex, 0)
        g.glDrawBuffer(g.GL_NONE)
        g.glReadBuffer(g.GL_NONE)
        g.glViewport(0, 0, AREA_MAP, AREA_MAP)
        g.glEnable(g.GL_DEPTH_TEST)
        g.glDepthMask(True)
        g.glClear(g.GL_DEPTH_BUFFER_BIT)
        self.depth.use(u_vp=vp, u_model=np.eye(4), u_ground=0)
        self.solid.draw()
        g.glDeleteFramebuffers(1, [fbo])
        g.glActiveTexture(g.GL_TEXTURE0)
        return tex

    def free(self, renderer=None):
        self.restore(renderer)
        for b in (self.solid, self.cone, self.marks, self.smoke):
            b.free()
        for p in (self.sky, self.land, self.depth, self.flat, self.car):
            if p:
                g.glDeleteProgram(p.id)
        g.glDeleteTextures(len(self.area), self.area)
        g.glDeleteVertexArrays(1, [self.empty])

    # -- tire marks ------------------------------------------------------
    def add_marks(self, quads):
        """quads: (n, 6, 6) floats: place, picture place, strength."""
        for q in quads:
            self.marks.put(q, self.mark_at*6)
            self.mark_at = (self.mark_at+1) % MARKS
            self.mark_used = min(self.mark_used+1, MARKS)

    def clear_marks(self):
        self.mark_at = self.mark_used = 0

    # -- the two hooks ---------------------------------------------------
    def before(self, renderer, f, s):
        """s: what the session says about this moment (see playrun.Session.scene_now)."""
        night = 1. if s["night"] else 0.
        sun = SUN_NIGHT if s["night"] else SUN_DAY
        vp, eye = s["vp"], s["eye"]
        g.glDisable(g.GL_DEPTH_TEST)
        g.glDepthMask(False)
        g.glBindVertexArray(self.empty)
        self.sky.use(u_inv=np.linalg.inv(vp), u_eye=eye, u_sunD=sun, u_night=night)
        g.glDrawArrays(g.GL_TRIANGLES, 0, 3)
        g.glDepthMask(True)
        g.glEnable(g.GL_DEPTH_TEST)
        g.glClear(g.GL_DEPTH_BUFFER_BIT)
        g.glActiveTexture(g.GL_TEXTURE0+V.U_SUN)
        g.glBindTexture(g.GL_TEXTURE_2D, renderer.sun)
        g.glActiveTexture(g.GL_TEXTURE0+8)
        g.glBindTexture(g.GL_TEXTURE_2D, self.area[1 if s["night"] else 0])
        for unit, tex in ((0, renderer.contact[1]), (1, renderer.contact[3])):
            g.glActiveTexture(g.GL_TEXTURE0+unit)
            g.glBindTexture(g.GL_TEXTURE_2D, tex)
        p = self.land
        road = W.ROAD
        p.use(u_vp=vp, u_model=np.eye(4), u_ground=1, u_eye=eye, u_sunD=sun, u_night=night, u_toCar=s["toCar"], u_carSun=f["sunM"],
              u_areaM=self.area_night if s["night"] else self.area_m, u_place=f["place"], u_half=f["half"], u_air=s["air"],
              u_brake=s["brake"], u_back=s["back"], u_beam=s["beam"], u_headDir=s["headDir"], u_headColor=s["headColor"],
              u_road=(road["x"], road["z"], road["hx"], road["hz"]))
        for name, rows in (("u_head", s["heads"]), ("u_tail", s["tails"])):
            p.set(name, np.asarray(rows, "f4"))
        p.set("u_cone", s["cones"])
        p.set("u_cones", len(s["cones"]))
        p.set("u_lamp", s["lamps"])
        p.set("u_lamps", len(s["lamps"]))
        g.glBindVertexArray(self.empty)
        g.glDrawArrays(g.GL_TRIANGLE_STRIP, 0, 4)
        p.set("u_ground", 0)
        p.set("u_cones", 0)
        self.solid.draw()
        for m in s["cone_places"]:
            p.set("u_model", m)
            self.cone.draw()
        if self.mark_used:
            g.glEnable(g.GL_BLEND)
            g.glBlendFunc(g.GL_SRC_ALPHA, g.GL_ONE_MINUS_SRC_ALPHA)
            g.glDepthMask(False)
            g.glEnable(g.GL_POLYGON_OFFSET_FILL)
            g.glPolygonOffset(-2., -6.)
            self.flat.use(u_vp=vp, u_color=(.012, .011, .01), u_round=0)
            self.marks.draw(self.mark_used*6)
            g.glDisable(g.GL_POLYGON_OFFSET_FILL)
            g.glDepthMask(True)
            g.glDisable(g.GL_BLEND)
        if self.car:
            if renderer.main is not self.car:
                self.original = renderer.main
                renderer.main = self.car
            self.car.use(u_rot=s["rot"], u_dark=night, u_wsun=sun)

    def after(self, renderer, f, s):
        self.restore(renderer)
        puffs = s["puffs"]
        if not len(puffs):
            return
        right, up = s["right"], s["upward"]
        a = np.zeros((len(puffs), 6, 6), "f4")
        corners = ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1))
        for k, (x, y) in enumerate(corners):
            a[:, k, :3] = puffs[:, :3]+puffs[:, 3, None]*(right*x+up*y)
            a[:, k, 3], a[:, k, 4] = x, y
            a[:, k, 5] = puffs[:, 4]
        self.smoke.put(a)
        g.glEnable(g.GL_BLEND)
        g.glBlendFunc(g.GL_SRC_ALPHA, g.GL_ONE_MINUS_SRC_ALPHA)
        g.glDepthMask(False)
        self.flat.use(u_vp=s["vp"], u_color=(.20, .20, .22) if s["night"] else (.66, .66, .67), u_round=1)
        self.smoke.draw(len(puffs)*6)
        g.glDepthMask(True)
        g.glDisable(g.GL_BLEND)

    def restore(self, renderer):
        """The view's own car shader back."""
        if renderer is not None and self.original is not None and renderer.main is self.car:
            renderer.main = self.original
