"""Shaded views of the system model with VTK, for the drawings and the report."""
import math

import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
import numpy as np


def mesh(shapes, tol=2.0, ang=0.35):
    """Triangles of a list of solids as (points, faces)."""
    P, F, n = [], [], 0
    for s in shapes:
        v, t = s.tessellate(tol, ang)
        P.append(np.array([(p.x, p.y, p.z) for p in v], dtype=float))
        F.append(np.array(t, dtype=np.int64) + n)
        n += len(v)
    return np.vstack(P), np.vstack(F)


def poly(P, F):
    pd = vtk.vtkPolyData()
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(P, deep=True))
    c = np.hstack([np.full((len(F), 1), 3, dtype=np.int64), F]).ravel()
    ca = vtk.vtkCellArray()
    ca.SetCells(len(F), numpy_to_vtkIdTypeArray(c, deep=True))
    pd.SetPoints(pts)
    pd.SetPolys(ca)
    return pd


class Scene:
    def __init__(self, parts, tol=2.0, hide=(), exist_alpha=1.0, ground=None):
        self.ren = vtk.vtkRenderer()
        self.ren.SetBackground(1, 1, 1)
        self.actors = {}
        for p in parts:
            if any(h in p.name or h == p.group for h in hide):
                continue
            P, F = mesh(p.shapes, tol)
            pd = poly(P, F)
            nm = vtk.vtkPolyDataNormals()
            nm.SetInputData(pd)
            nm.SplittingOn()
            nm.SetFeatureAngle(35)
            nm.ComputePointNormalsOn()
            m = vtk.vtkPolyDataMapper()
            m.SetInputConnection(nm.GetOutputPort())
            m.ScalarVisibilityOff()
            a = vtk.vtkActor()
            a.SetMapper(m)
            q = a.GetProperty()
            q.SetColor(*p.colour)
            q.SetAmbient(0.32)
            q.SetDiffuse(0.72)
            q.SetSpecular(0.08)
            if not p.new:
                q.SetOpacity(exist_alpha)
            self.ren.AddActor(a)
            fe = vtk.vtkFeatureEdges()
            fe.SetInputData(vtk_clean(pd))
            fe.SetFeatureAngle(35)
            fe.BoundaryEdgesOff()
            fe.ManifoldEdgesOff()
            fe.NonManifoldEdgesOff()
            em = vtk.vtkPolyDataMapper()
            em.SetInputConnection(fe.GetOutputPort())
            em.ScalarVisibilityOff()
            em.SetResolveCoincidentTopologyToPolygonOffset()
            e = vtk.vtkActor()
            e.SetMapper(em)
            e.GetProperty().SetColor(*((0.62, 0.63, 0.64) if not p.new else (0.16, 0.18, 0.21)))
            e.GetProperty().SetLineWidth(1.0)
            self.ren.AddActor(e)
            self.actors[p.name] = (a, e)
        if ground:
            x0, y0, x1, y1 = ground
            P = np.array([(x0, y0, -12), (x1, y0, -12), (x1, y1, -12), (x0, y1, -12)], float)
            m = vtk.vtkPolyDataMapper()
            m.SetInputData(poly(P, np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)))
            a = vtk.vtkActor()
            a.SetMapper(m)
            q = a.GetProperty()
            q.SetColor(0.93, 0.93, 0.915)
            q.LightingOff()
            self.ren.AddActor(a)
        self.w = vtk.vtkRenderWindow()
        self.w.SetOffScreenRendering(1)
        self.w.AddRenderer(self.ren)
        self.w.SetMultiSamples(8)
        l = vtk.vtkLight()
        l.SetLightTypeToCameraLight()
        l.SetPosition(-0.6, 0.9, 1.2)
        l.SetIntensity(0.75)
        self.ren.AddLight(l)

    def shot(self, path, size, target, direction, scale=None, up=(0, 0, 1), parallel=True, dist=200000):
        c = self.ren.GetActiveCamera()
        d = np.array(direction, float)
        d /= np.linalg.norm(d)
        t = np.array(target, float)
        c.SetFocalPoint(*t)
        c.SetPosition(*(t - d * dist))
        c.SetViewUp(*up)
        c.SetParallelProjection(1 if parallel else 0)
        if scale:
            c.SetParallelScale(scale)
        else:
            self.ren.ResetCamera()
        self.ren.ResetCameraClippingRange()
        self.w.SetSize(*size)
        self.w.Render()
        f = vtk.vtkWindowToImageFilter()
        f.SetInput(self.w)
        f.ReadFrontBufferOff()
        f.Update()
        wr = vtk.vtkPNGWriter()
        wr.SetFileName(path)
        wr.SetInputConnection(f.GetOutputPort())
        wr.Write()


def vtk_clean(pd):
    c = vtk.vtkCleanPolyData()
    c.SetInputData(pd)
    c.SetTolerance(0)
    c.Update()
    return c.GetOutput()
