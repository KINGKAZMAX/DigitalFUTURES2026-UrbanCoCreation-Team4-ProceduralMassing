# -*- coding: utf-8 -*-
"""
team4_massing.py  —  DigitalFUTURES 2026 / shanghai_site.3dm
程序化体量生成（仅体量/轮廓，不做立面）  ——  只作用于 team4 = 图层 "site A"

流程：team4 边界曲线 -> inward offset(退线) -> 可建范围 -> SDF 距离场
      -> 4 种体量原型(标量场 + 等值线 + 退台挤出) -> transition 连续过渡 -> bake 到独立图层

可复用：只依赖一条闭合边界（默认从 "site A::region" 布尔并集派生；也可设 BOUNDARY_ID）。
运行：在 Rhino 里 exec 本文件；用全局变量 STAGE / RATIO / TRANSITION 控制。

STAGE:
  'field'         仅生成 + 可视化 SDF 距离场热力图
  'typeA/B/C/D'   生成单一体量类型
  'transition'    沿 尖点->外缘 轴线的连续过渡体量家族（TRANSITION 控制相位）
  'all'           完整跑：4 类型各自 bake 到独立图层 + 过渡族（步骤7验收）
RATIO=(a,b)  面积比（0.5/0.5→内凹缺口, 0.2/0.75→趋近实心）
TRANSITION   0→1 过渡相位
"""
import Rhino
import scriptcontext as sc
import rhinoscriptsyntax as rs
import System
import math

doc = sc.doc
tol = doc.ModelAbsoluteTolerance

# ----------------------------- CONFIG -----------------------------
SOURCE_REGION_LAYER = "site A::region"
try: BOUNDARY_ID
except NameError: BOUNDARY_ID = None

SETBACK   = 8.0
CELL      = 6.0
HMIN      = 9.0
HMAX      = 66.0
HPOW      = 0.85
HREF_FRAC = 0.55       # 高度饱和深度 = HREF_FRAC * 最大深度
N_TERRACE = 4

try: RATIO
except NameError: RATIO = (0.5, 0.5)
try: TRANSITION
except NameError: TRANSITION = 0.5
try: STAGE
except NameError: STAGE = "all"

LAY = {
    "wip":   ("team4_wip",        (255, 0, 255)),
    "field": ("team4_field",      (120,120,120)),
    "A":     ("team4_typeA",      (232, 90, 70)),
    "B":     ("team4_typeB",      (70, 150, 232)),
    "C":     ("team4_typeC",      (95, 195, 120)),
    "D":     ("team4_typeD",      (225, 175, 60)),
    "T":     ("team4_transition", (180, 110, 220)),
}
TYPE_LABEL = {"A":u"双板夹缝","B":u"内院/甜甜圈","C":u"偏心内院","D":u"L型退台"}

# ----------------------------- helpers -----------------------------
def clamp(v, a, b):
    return a if v < a else (b if v > b else v)

def area_of(c):
    if c is None or not c.IsClosed: return 0.0
    amp = Rhino.Geometry.AreaMassProperties.Compute(c)
    return amp.Area if amp else 0.0

def ensure_layer(key):
    name, rgb = LAY[key]
    if not rs.IsLayer(name): rs.AddLayer(name, rgb)
    return name

def clear_layer(key):
    idx = doc.Layers.FindByFullPath(LAY[key][0], -1)
    if idx < 0:
        return
    st = Rhino.DocObjects.ObjectEnumeratorSettings()
    st.NormalObjects = True; st.HiddenObjects = True; st.LockedObjects = True
    for o in list(doc.Objects.GetObjectList(st)):    # 先物化再删(含隐藏/锁定)，避免惰性枚举漏删
        if o.Attributes.LayerIndex == idx:
            doc.Objects.Delete(o, True)

def set_layer_visible(key, vis):
    idx = doc.Layers.FindByFullPath(LAY[key][0], -1)
    if idx >= 0:
        l = doc.Layers[idx]; l.IsVisible = vis; l.CommitChanges()

def add_curve(crv, key, rgb=None):
    ensure_layer(key); gid = doc.Objects.AddCurve(crv)
    rs.ObjectLayer(gid, LAY[key][0])
    if rgb: rs.ObjectColor(gid, rgb)
    return gid

def add_brep(brep, key, rgb=None):
    ensure_layer(key)
    attr = Rhino.DocObjects.ObjectAttributes()
    attr.LayerIndex = doc.Layers.FindByFullPath(LAY[key][0], -1)
    attr.WireDensity = -1                     # 关闭曲面等参线，shaded 更干净
    if rgb:
        attr.ObjectColor = System.Drawing.Color.FromArgb(rgb[0], rgb[1], rgb[2])
        attr.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
    return doc.Objects.AddBrep(brep, attr)

# ----------------------------- boundary + offset -----------------------------
def get_boundary():
    if BOUNDARY_ID:
        c = rs.coercecurve(BOUNDARY_ID)
        if c: return c.DuplicateCurve()
    idx = doc.Layers.FindByFullPath(SOURCE_REGION_LAYER, -1)
    crvs = []
    for o in (doc.Objects.FindByLayer(doc.Layers[idx]) or []):
        g = o.Geometry
        if isinstance(g, Rhino.Geometry.Curve) and g.IsClosed:
            crvs.append(g.DuplicateCurve())
    uni = Rhino.Geometry.Curve.CreateBooleanUnion(crvs, tol)
    return max(list(uni), key=area_of)

def inward_offset(boundary, dist):
    plane = Rhino.Geometry.Plane.WorldXY
    style = Rhino.Geometry.CurveOffsetCornerStyle.Sharp
    A0 = area_of(boundary); best = None
    for d in (dist, -dist):
        seg = boundary.Offset(plane, d, tol, style)
        if not seg: continue
        seg = list(seg)
        if sum(area_of(c) for c in seg) < A0 * 0.999:
            loop = max(seg, key=area_of)
            if best is None or area_of(loop) > area_of(best):
                best = loop
    return best

# ----------------------------- Field: SDF + 主轴 + 横向剖面 -----------------------------
class Field:
    def __init__(self, buildable, cell):
        self.crv = buildable; self.cell = cell
        bb = buildable.GetBoundingBox(True)
        self.x0 = bb.Min.X - cell            # 外扩一圈 -> 负值环 -> 等值线闭合
        self.y0 = bb.Min.Y - cell
        self.nx = int((bb.Max.X - bb.Min.X)/cell) + 4
        self.ny = int((bb.Max.Y - bb.Min.Y)/cell) + 4
        self._axes(); self._sample(); self._profile()

    def xy(self, i, j): return (self.x0 + i*self.cell, self.y0 + j*self.cell)

    def _axes(self):
        pl = self.crv.DivideByCount(400, True)
        pts = [self.crv.PointAt(t) for t in pl]
        n = len(pts)
        cx = sum(p.X for p in pts)/n; cy = sum(p.Y for p in pts)/n
        sxx=sxy=syy=0.0
        for p in pts:
            dx=p.X-cx; dy=p.Y-cy; sxx+=dx*dx; sxy+=dx*dy; syy+=dy*dy
        sxx/=n; sxy/=n; syy/=n
        tr=sxx+syy; det=sxx*syy-sxy*sxy
        disc=math.sqrt(max(0.0, tr*tr/4.0-det)); l1=tr/2.0+disc
        if abs(sxy)>1e-9: ex,ey=(l1-syy),sxy
        else: ex,ey=((1.0,0.0) if sxx>=syy else (0.0,1.0))
        m=math.hypot(ex,ey); self.ex,self.ey=ex/m,ey/m
        self.px,self.py=-self.ey,self.ex; self.cx,self.cy=cx,cy

    def _uv(self, x, y):
        dx=x-self.cx; dy=y-self.cy
        return dx*self.ex+dy*self.ey, dx*self.px+dy*self.py

    def _sample(self):
        crv=self.crv; plane=Rhino.Geometry.Plane.WorldXY
        Inside=Rhino.Geometry.PointContainment.Inside
        self.sdf=[[0.0]*self.nx for _ in range(self.ny)]
        self.u=[[0.0]*self.nx for _ in range(self.ny)]
        self.s=[[0.0]*self.nx for _ in range(self.ny)]
        self.inside=[[False]*self.nx for _ in range(self.ny)]
        self.umin=1e18; self.umax=-1e18; self.sdfmax=0.0
        for j in range(self.ny):
            for i in range(self.nx):
                x,y=self.xy(i,j); pt=Rhino.Geometry.Point3d(x,y,0)
                rc,t=crv.ClosestPoint(pt)
                d=pt.DistanceTo(crv.PointAt(t)) if rc else 0.0
                ins=(crv.Contains(pt,plane,tol)==Inside)
                self.inside[j][i]=ins; self.sdf[j][i]=d if ins else -d
                u,s=self._uv(x,y); self.u[j][i]=u; self.s[j][i]=s
                if ins:
                    if u<self.umin:self.umin=u
                    if u>self.umax:self.umax=u
                    if d>self.sdfmax:self.sdfmax=d

    def _profile(self):
        NB=60; self.NB=NB
        smin=[1e18]*NB; smax=[-1e18]*NB
        span=max(1e-6,self.umax-self.umin)
        for j in range(self.ny):
            for i in range(self.nx):
                if not self.inside[j][i]:continue
                b=int(clamp((self.u[j][i]-self.umin)/span*(NB-1),0,NB-1))
                sv=self.s[j][i]
                if sv<smin[b]:smin[b]=sv
                if sv>smax[b]:smax[b]=sv
        for b in range(NB):
            if smin[b]>smax[b]: smin[b]=0.0; smax[b]=0.0
        def smooth(a):
            for _ in range(3):
                o=a[:]
                for b in range(1,NB-1): o[b]=(a[b-1]+2*a[b]+a[b+1])/4.0
                a=o
            return a
        smin=smooth(smin); smax=smooth(smax)
        self.center=[(smin[b]+smax[b])/2.0 for b in range(NB)]
        self.half=[max(1.0,(smax[b]-smin[b])/2.0) for b in range(NB)]
        self.apex_at_umin = (sum(self.half[:8])/8.0 <= sum(self.half[-8:])/8.0)

    def _bin(self,j,i):
        span=max(1e-6,self.umax-self.umin)
        return int(clamp((self.u[j][i]-self.umin)/span*(self.NB-1),0,self.NB-1))
    def un(self,j,i):
        span=max(1e-6,self.umax-self.umin); t=(self.u[j][i]-self.umin)/span
        return t if self.apex_at_umin else (1.0-t)
    def s_rel(self,j,i): return self.s[j][i]-self.center[self._bin(j,i)]
    def half_at(self,j,i): return self.half[self._bin(j,i)]

# ----------------------------- 类型标量场 -----------------------------
def vlevel():
    a,b=RATIO; return 2.0*min(a,b)/max(1e-6,(a+b))   # 1@0.5/0.5, ->0 skewed

def type_field(F, which, vl=None):
    if vl is None: vl=vlevel()
    Lax=F.umax-F.umin
    out=[[-1e9]*F.nx for _ in range(F.ny)]
    for j in range(F.ny):
        for i in range(F.nx):
            b=F.sdf[j][i]
            hw=F.half_at(j,i); sr=F.s_rel(j,i); un=F.un(j,i)
            if which=='A':                          # 双板夹缝：沿两长边两条独立细板 + 中央缝，两端切断
                gap=hw*(0.12+0.40*vl)
                f=min(b, abs(sr)-gap, (un-0.10)*Lax, (0.92-un)*Lax)
            elif which=='B':                        # 内院/甜甜圈：外环 + 中心院
                cd=hw*(0.85-0.55*vl); f=min(b, cd-b)
            elif which=='C':                        # 偏心内院：院子偏向 +s 侧
                cd=hw*(0.85-0.55*vl); soff=-0.15*hw
                f=min(b, max(cd-b, soff-sr))
            elif which=='D':                        # L型退台：挖去外缘+s角
                u0=1.0-0.55*vl; s0=hw*(0.5-0.45*vl)
                f=min(b, max((u0-un)*Lax, s0-sr))
            else:
                f=b
            out[j][i]=f
    return out

def transition_field(F, t, spatial=True):
    fs=[type_field(F,w) for w in ('A','B','C','D')]
    out=[[-1e9]*F.nx for _ in range(F.ny)]
    for j in range(F.ny):
        for i in range(F.nx):
            tau = clamp(3.0*(F.un(j,i)+(t-0.5)),0,3) if spatial else 3.0*t
            k=min(int(tau),2); fr=tau-k
            out[j][i]=fs[k][j][i]*(1-fr)+fs[k+1][j][i]*fr
    return out

def height_field(F):
    bref=max(1.0, HREF_FRAC*F.sdfmax)
    H=[[0.0]*F.nx for _ in range(F.ny)]
    for j in range(F.ny):
        for i in range(F.nx):
            t=clamp(F.sdf[j][i]/bref,0,1); H[j][i]=HMIN+(HMAX-HMIN)*(t**HPOW)
    return H

# ----------------------------- 等值线 (mesh-plane) + 退台挤出 -----------------------------
def smooth_loop(c):
    """Douglas-Peucker 化简，去掉网格锯齿，得到清爽多边形轮廓。"""
    rc, poly = c.TryGetPolyline()
    if rc and poly and poly.Count >= 5:
        poly.ReduceSegments(CELL * 0.9)
        if poly.Count >= 4:
            pc = poly.ToPolylineCurve()
            if pc and pc.IsClosed and area_of(pc) > 0:
                return pc
    return c

def contour_zero(F, vals, smooth=True):
    """vals[j][i] 标量场，取零等值线为闭合曲线（xy 平面 z=0）。"""
    mesh=Rhino.Geometry.Mesh()
    for j in range(F.ny):
        for i in range(F.nx):
            x,y=F.xy(i,j); mesh.Vertices.Add(x,y,vals[j][i])
    def vid(i,j): return j*F.nx+i
    for j in range(F.ny-1):
        for i in range(F.nx-1):
            mesh.Faces.AddFace(vid(i,j),vid(i+1,j),vid(i+1,j+1),vid(i,j+1))
    plane=Rhino.Geometry.Plane(Rhino.Geometry.Point3d(0,0,0), Rhino.Geometry.Vector3d.ZAxis)
    pls=Rhino.Geometry.Intersect.Intersection.MeshPlane(mesh,plane)
    loops=[]
    amin=(CELL*1.6)**2
    if pls:
        for pl in pls:
            if pl is None or pl.Count<4: continue
            if pl[0].DistanceTo(pl[pl.Count-1])>tol: pl.Add(pl[0])
            c=pl.ToPolylineCurve()
            if c and c.IsClosed and area_of(c)>=amin:
                loops.append(smooth_loop(c) if smooth else c)
    return loops

def _classify(loops):
    """按 even-odd 嵌套判定外环/洞口。"""
    Inside=Rhino.Geometry.PointContainment.Inside
    plane=Rhino.Geometry.Plane.WorldXY
    cent=[]
    for c in loops:
        amp=Rhino.Geometry.AreaMassProperties.Compute(c)
        cent.append(amp.Centroid if amp else c.PointAtStart)
    outers=[]; holes=[]
    for a in range(len(loops)):
        depth=0
        for b in range(len(loops)):
            if a!=b and loops[b].Contains(cent[a], plane, tol)==Inside:
                depth+=1
        (holes if depth%2 else outers).append(loops[a])
    return outers, holes

def band_solids(loops, zlo, zhi):
    """外环减洞口 -> 闭合实体 band。"""
    if not loops: return []
    h=zhi-zlo
    outers, holes=_classify(loops)
    def capped(c):
        cc=c.DuplicateCurve(); cc.Translate(0,0,zlo)
        ext=Rhino.Geometry.Extrusion.Create(cc, h, True)
        return ext.ToBrep() if ext else None
    solids=[s for s in (capped(c) for c in outers) if s]
    hsolids=[s for s in (capped(c) for c in holes) if s]
    if not solids: return []
    if hsolids:
        res=Rhino.Geometry.Brep.CreateBooleanDifference(solids, hsolids, tol)
        if res: return list(res)
    return solids

def make_massing(F, ffield, H, key):
    clear_layer(key); ensure_layer(key)
    n=0; nclosed=0
    for k in range(N_TERRACE):
        zlo=HMAX*k/float(N_TERRACE); zhi=HMAX*(k+1)/float(N_TERRACE)
        phi=[[min(ffield[j][i], H[j][i]-zlo) for i in range(F.nx)] for j in range(F.ny)]
        loops=contour_zero(F, phi)
        for solid in band_solids(loops, zlo, zhi):
            if solid is None or not solid.IsValid: continue
            if solid.IsSolid: nclosed+=1
            add_brep(solid, key, LAY[key][1]); n+=1
    return n, nclosed

# ----------------------------- SDF 可视化 -----------------------------
def jet(t):
    t=clamp(t,0.0,1.0)
    return System.Drawing.Color.FromArgb(
        int(clamp(1.5-abs(4*t-3),0,1)*255),
        int(clamp(1.5-abs(4*t-2),0,1)*255),
        int(clamp(1.5-abs(4*t-1),0,1)*255))

def viz_field(F):
    clear_layer("field"); ensure_layer("field")
    mesh=Rhino.Geometry.Mesh()
    for j in range(F.ny):
        for i in range(F.nx):
            x,y=F.xy(i,j); mesh.Vertices.Add(x,y,0.0)
    def vid(i,j): return j*F.nx+i
    for j in range(F.ny-1):
        for i in range(F.nx-1):
            mesh.Faces.AddFace(vid(i,j),vid(i+1,j),vid(i+1,j+1),vid(i,j+1))
    smax=max(1.0,F.sdfmax)
    for j in range(F.ny):
        for i in range(F.nx):
            mesh.VertexColors.Add(jet(F.sdf[j][i]/smax) if F.inside[j][i]
                                  else System.Drawing.Color.FromArgb(55,55,60))
    mesh.Normals.ComputeNormals()
    gid=doc.Objects.AddMesh(mesh); rs.ObjectLayer(gid, LAY["field"][0])

# ----------------------------- MAIN -----------------------------
def build_base():
    boundary=get_boundary(); buildable=inward_offset(boundary, SETBACK)
    clear_layer("wip"); ensure_layer("wip")
    add_curve(boundary,"wip",(255,0,255)); add_curve(buildable,"wip",(0,200,255))
    return boundary, buildable, Field(buildable, CELL)

def main():
    boundary, buildable, F = build_base()
    global _BND, _BLD, _F
    _BND, _BLD, _F = boundary, buildable, F      # 暴露给交互式复用（3联过渡等）
    print("boundary={:.0f}  buildable={:.0f}  grid={}x{}  depth_max={:.1f}m  apex_at_umin={}".format(
        area_of(boundary), area_of(buildable), F.nx, F.ny, F.sdfmax, F.apex_at_umin))
    if STAGE=="field":
        viz_field(F); print("field heatmap -> team4_field")
    elif STAGE in ("typeA","typeB","typeC","typeD"):
        set_layer_visible("field", False)
        w=STAGE[-1]; H=height_field(F)
        n,nc=make_massing(F, type_field(F,w), H, w)
        print("type {} ({}) RATIO={}  solids={} closed={}".format(w,TYPE_LABEL[w],RATIO,n,nc))
    elif STAGE=="transition":
        set_layer_visible("field", False)
        H=height_field(F)
        n,nc=make_massing(F, transition_field(F, TRANSITION), H, "T")
        print("transition t={}  solids={} closed={}".format(TRANSITION,n,nc))
    elif STAGE=="all":
        set_layer_visible("field", False); clear_layer("field")
        H=height_field(F); tot=0; clo=0
        for w in ("A","B","C","D"):
            n,nc=make_massing(F, type_field(F,w), H, w); tot+=n; clo+=nc
            print("  type {} -> {} solids ({} closed)".format(w,n,nc))
        n,nc=make_massing(F, transition_field(F, TRANSITION), H, "T"); tot+=n; clo+=nc
        print("  transition(t={}) -> {} solids ({} closed)".format(TRANSITION,n,nc))
        print("ALL done: {} solids, {} closed".format(tot,clo))
    doc.Views.Redraw()

main()
