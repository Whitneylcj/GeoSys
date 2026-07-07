"""Tkinter GUI for the small GIS homework system."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .contours import generate_grid_contours, generate_tin_contours
from .export_utils import export_topology_tables
from .geometry import bbox_of_points
from .grid import densify_grid, generate_grid
from .models import ContourLine, DataPoint, GridModel, Triangle, TopologyModel, load_points, point_origin
from .renderer import ViewTransform, padded_bbox, render_scene
from .smoothing import smooth_contours, smooth_grid_contours_without_crossing
from .tin import bowyer_watson, convex_hull
from .topology import build_topology_from_contours, find_polygon_at, polygon_points


class GISApp(tk.Tk):
    """Main tkinter application with controls on the left and canvas on the right."""

    def __init__(self):
        super().__init__()
        self.title("GIS Homework Mapping System")
        self.geometry("1280x860")

        root = Path(__file__).resolve().parents[1]
        self.data_path = root / "data" / "raw_points.csv"
        self.output_figures = root / "outputs" / "figures"
        self.output_tables = root / "outputs" / "tables"

        self.points: list[DataPoint] = []
        self.origin_X = 0.0
        self.origin_Y = 0.0
        self.bbox: tuple[float, float, float, float] | None = None
        self.grid: GridModel | None = None
        self.base_grid: GridModel | None = None
        self.hull: list[DataPoint] = []
        self.triangles: list[Triangle] = []
        self.grid_contours: list[ContourLine] = []
        self.tin_contours: list[ContourLine] = []
        self.smooth_grid_contours: list[ContourLine] = []
        self.smooth_tin_contours: list[ContourLine] = []
        self.topology: TopologyModel | None = None
        self.selected_grid_i: int | None = None
        self.selected_grid_j: int | None = None
        self.transform = ViewTransform((-1.0, 1.0, -1.0, 1.0), 800, 600)

        self._build_variables()
        self._build_layout()
        self.load_data()

    def _build_variables(self) -> None:
        self.nx_var = tk.StringVar(value="20")
        self.ny_var = tk.StringVar(value="20")
        self.sx_var = tk.StringVar(value="2")
        self.sy_var = tk.StringVar(value="2")
        self.interval_var = tk.StringVar(value="50")
        self.smooth_iter_var = tk.StringVar(value="2")
        self.method_var = tk.StringVar(value="idw")
        self.show_points_var = tk.BooleanVar(value=True)
        self.show_names_var = tk.BooleanVar(value=True)
        self.show_grid_var = tk.BooleanVar(value=False)
        self.show_grid_z_var = tk.BooleanVar(value=False)
        self.show_hull_var = tk.BooleanVar(value=False)
        self.show_tin_var = tk.BooleanVar(value=False)
        self.show_tri_ids_var = tk.BooleanVar(value=False)
        self.show_grid_contours_var = tk.BooleanVar(value=False)
        self.show_tin_contours_var = tk.BooleanVar(value=False)
        self.show_contour_labels_var = tk.BooleanVar(value=True)
        self.show_smooth_var = tk.BooleanVar(value=False)
        self.show_topology_arcs_var = tk.BooleanVar(value=False)
        self.show_polygons_var = tk.BooleanVar(value=False)

    def _build_layout(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        control_outer = ttk.Frame(self, padding=8)
        control_outer.grid(row=0, column=0, sticky="ns")
        canvas_frame = ttk.Frame(self)
        canvas_frame.grid(row=0, column=1, sticky="nsew")
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(canvas_frame, bg="white")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(canvas_frame, textvariable=self.status_var, anchor="w").grid(row=1, column=0, sticky="ew")
        self.canvas.bind("<Configure>", lambda event: self.redraw())
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Button-1>", self._on_click)

        self._group_data(control_outer).pack(fill="x", pady=3)
        self._group_grid(control_outer).pack(fill="x", pady=3)
        self._group_tin(control_outer).pack(fill="x", pady=3)
        self._group_contours(control_outer).pack(fill="x", pady=3)
        self._group_topology(control_outer).pack(fill="x", pady=3)

    def _entry_row(self, parent, label: str, variable: tk.StringVar):
        row = ttk.Frame(parent)
        ttk.Label(row, text=label, width=12).pack(side="left")
        ttk.Entry(row, textvariable=variable, width=8).pack(side="left")
        return row

    def _group_data(self, parent):
        frame = ttk.LabelFrame(parent, text="数据与显示", padding=6)
        ttk.Button(frame, text="加载数据", command=self.load_data).pack(fill="x")
        ttk.Checkbutton(frame, text="显示原始点", variable=self.show_points_var, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(frame, text="显示点名", variable=self.show_names_var, command=self.redraw).pack(anchor="w")
        ttk.Button(frame, text="保存当前图像", command=self.save_current_image).pack(fill="x", pady=(4, 0))
        ttk.Button(frame, text="清空图层", command=self.clear_layers).pack(fill="x")
        return frame

    def _group_grid(self, parent):
        frame = ttk.LabelFrame(parent, text="格网模型", padding=6)
        self._entry_row(frame, "格网 nx", self.nx_var).pack(fill="x")
        self._entry_row(frame, "格网 ny", self.ny_var).pack(fill="x")
        ttk.Combobox(frame, textvariable=self.method_var, values=["idw", "directional"], state="readonly", width=16).pack(fill="x")
        ttk.Button(frame, text="生成格网", command=self.generate_grid_action).pack(fill="x", pady=(4, 0))
        ttk.Checkbutton(frame, text="显示/隐藏格网", variable=self.show_grid_var, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(frame, text="显示/隐藏格网结点 z 值", variable=self.show_grid_z_var, command=self.redraw).pack(anchor="w")
        self._entry_row(frame, "加密 sx", self.sx_var).pack(fill="x")
        self._entry_row(frame, "加密 sy", self.sy_var).pack(fill="x")
        ttk.Button(frame, text="加密格网", command=self.densify_grid_action).pack(fill="x")
        ttk.Button(frame, text="恢复原始格网", command=self.restore_grid_action).pack(fill="x")
        return frame

    def _group_tin(self, parent):
        frame = ttk.LabelFrame(parent, text="TIN 模型", padding=6)
        ttk.Button(frame, text="生成凸包", command=self.generate_hull_action).pack(fill="x")
        ttk.Button(frame, text="生成 TIN", command=self.generate_tin_action).pack(fill="x")
        ttk.Checkbutton(frame, text="显示/隐藏凸包", variable=self.show_hull_var, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(frame, text="显示/隐藏 TIN", variable=self.show_tin_var, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(frame, text="显示三角形编号", variable=self.show_tri_ids_var, command=self.redraw).pack(anchor="w")
        return frame

    def _group_contours(self, parent):
        frame = ttk.LabelFrame(parent, text="等值线", padding=6)
        self._entry_row(frame, "等值距", self.interval_var).pack(fill="x")
        self._entry_row(frame, "光滑次数", self.smooth_iter_var).pack(fill="x")
        ttk.Button(frame, text="生成格网等值线", command=self.generate_grid_contours_action).pack(fill="x")
        ttk.Button(frame, text="生成 TIN 等值线", command=self.generate_tin_contours_action).pack(fill="x")
        ttk.Button(frame, text="生成光滑格网等值线", command=self.smooth_grid_contours_action).pack(fill="x")
        ttk.Button(frame, text="生成光滑 TIN 等值线", command=self.smooth_tin_contours_action).pack(fill="x")
        ttk.Checkbutton(frame, text="显示/隐藏格网等值线", variable=self.show_grid_contours_var, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(frame, text="显示/隐藏 TIN 等值线", variable=self.show_tin_contours_var, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(frame, text="显示等值线标注", variable=self.show_contour_labels_var, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(frame, text="显示折线 / 光滑线", variable=self.show_smooth_var, command=self.redraw).pack(anchor="w")
        return frame

    def _group_topology(self, parent):
        frame = ttk.LabelFrame(parent, text="拓扑与输出", padding=6)
        ttk.Button(frame, text="建立拓扑", command=self.build_topology_action).pack(fill="x")
        ttk.Checkbutton(frame, text="显示/隐藏拓扑弧段", variable=self.show_topology_arcs_var, command=self.redraw).pack(anchor="w")
        ttk.Checkbutton(frame, text="显示/隐藏多边形填充", variable=self.show_polygons_var, command=self.redraw).pack(anchor="w")
        ttk.Button(frame, text="输出拓扑表", command=self.export_topology_action).pack(fill="x")
        return frame

    def load_data(self) -> None:
        try:
            self.points = load_points(self.data_path)
            self.origin_X, self.origin_Y = point_origin(self.points)
            self.bbox = bbox_of_points(self.points)
            self.status_var.set(f"Loaded {len(self.points)} points")
            self.redraw()
        except Exception as exc:
            messagebox.showerror("加载失败", str(exc))

    def _parse_int(self, variable: tk.StringVar, name: str) -> int:
        value = int(variable.get())
        if value <= 0:
            raise ValueError(f"{name} 必须为正整数")
        return value

    def _parse_float(self, variable: tk.StringVar, name: str) -> float:
        value = float(variable.get())
        if value <= 0:
            raise ValueError(f"{name} 必须为正数")
        return value

    def generate_grid_action(self) -> None:
        try:
            nx = self._parse_int(self.nx_var, "nx")
            ny = self._parse_int(self.ny_var, "ny")
            self.grid = generate_grid(self.points, nx, ny, self.method_var.get())
            self.base_grid = self.grid
            self.show_grid_var.set(True)
            self.status_var.set(f"Generated grid: {(nx + 1) * (ny + 1)} nodes")
            self.redraw()
        except Exception as exc:
            messagebox.showerror("格网生成失败", str(exc))

    def densify_grid_action(self) -> None:
        try:
            if self.grid is None:
                raise ValueError("请先生成格网")
            if self.base_grid is None:
                self.base_grid = self.grid
            sx = self._parse_int(self.sx_var, "sx")
            sy = self._parse_int(self.sy_var, "sy")
            self.grid = densify_grid(self.grid, sx, sy)
            self.show_grid_var.set(True)
            self.status_var.set(f"Densified grid: {self.grid.nx} x {self.grid.ny} cells")
            self.redraw()
        except Exception as exc:
            messagebox.showerror("格网加密失败", str(exc))

    def restore_grid_action(self) -> None:
        if self.base_grid is not None:
            self.grid = self.base_grid
            self.redraw()

    def generate_hull_action(self) -> None:
        self.hull = convex_hull(self.points)
        self.show_hull_var.set(True)
        self.redraw()

    def generate_tin_action(self) -> None:
        self.triangles = bowyer_watson(self.points)
        self.show_tin_var.set(True)
        self.status_var.set(f"Generated TIN: {len(self.triangles)} triangles")
        self.redraw()

    def generate_grid_contours_action(self) -> None:
        try:
            if self.grid is None:
                raise ValueError("请先生成格网")
            interval = self._parse_float(self.interval_var, "等值距")
            self.grid_contours = generate_grid_contours(self.grid, interval)
            self.show_grid_contours_var.set(True)
            self.show_smooth_var.set(False)
            self.status_var.set(f"Grid contours: {len(self.grid_contours)} polylines")
            self.redraw()
        except Exception as exc:
            messagebox.showerror("格网等值线失败", str(exc))

    def generate_tin_contours_action(self) -> None:
        try:
            if not self.triangles:
                self.generate_tin_action()
            interval = self._parse_float(self.interval_var, "等值距")
            self.tin_contours = generate_tin_contours(self.triangles, interval)
            self.show_tin_contours_var.set(True)
            self.show_smooth_var.set(False)
            self.status_var.set(f"TIN contours: {len(self.tin_contours)} polylines")
            self.redraw()
        except Exception as exc:
            messagebox.showerror("TIN 等值线失败", str(exc))

    def smooth_grid_contours_action(self) -> None:
        try:
            if not self.grid_contours:
                self.generate_grid_contours_action()
            iterations = self._parse_int(self.smooth_iter_var, "光滑次数")
            self.smooth_grid_contours = smooth_grid_contours_without_crossing(self.grid_contours, iterations)
            self.show_grid_contours_var.set(True)
            self.show_smooth_var.set(True)
            self.redraw()
        except Exception as exc:
            messagebox.showerror("格网光滑失败", str(exc))

    def smooth_tin_contours_action(self) -> None:
        try:
            if not self.tin_contours:
                self.generate_tin_contours_action()
            iterations = self._parse_int(self.smooth_iter_var, "光滑次数")
            self.smooth_tin_contours = smooth_contours(self.tin_contours, iterations)
            self.show_tin_contours_var.set(True)
            self.show_smooth_var.set(True)
            self.redraw()
        except Exception as exc:
            messagebox.showerror("TIN 光滑失败", str(exc))

    def build_topology_action(self) -> None:
        try:
            if self.bbox is None:
                raise ValueError("请先加载数据")
            if not self.grid_contours:
                self.generate_grid_contours_action()
            self.topology = build_topology_from_contours(self.grid_contours, self.bbox, self.origin_X, self.origin_Y)
            self.show_topology_arcs_var.set(True)
            self.show_polygons_var.set(True)
            self.status_var.set(f"Topology: {len(self.topology.nodes)} nodes, {len(self.topology.arcs)} arcs, {len(self.topology.polygons)} polygons")
            self.redraw()
        except Exception as exc:
            messagebox.showerror("拓扑建立失败", str(exc))

    def export_topology_action(self) -> None:
        try:
            if self.topology is None:
                raise ValueError("请先建立拓扑")
            paths = export_topology_tables(self.topology, self.output_tables)
            messagebox.showinfo("输出完成", "\n".join(str(path) for path in paths.values()))
        except Exception as exc:
            messagebox.showerror("输出失败", str(exc))

    def clear_layers(self) -> None:
        self.grid = None
        self.base_grid = None
        self.hull = []
        self.triangles = []
        self.grid_contours = []
        self.tin_contours = []
        self.smooth_grid_contours = []
        self.smooth_tin_contours = []
        self.topology = None
        self.redraw()

    def save_current_image(self) -> None:
        try:
            path = filedialog.asksaveasfilename(
                initialdir=str(self.output_figures),
                initialfile="current_view.png",
                defaultextension=".png",
                filetypes=[("PNG", "*.png")],
            )
            if not path:
                return
            contours = self._visible_contours()
            render_scene(
                path,
                points=self.points if self.show_points_var.get() else None,
                bbox=self.bbox,
                grid=self.grid if self.show_grid_var.get() else None,
                hull=self.hull if self.show_hull_var.get() else None,
                triangles=self.triangles if self.show_tin_var.get() else None,
                contours=contours,
                topology=self.topology if self.show_topology_arcs_var.get() or self.show_polygons_var.get() else None,
                polygons=self.show_polygons_var.get(),
                names=self.show_names_var.get(),
                grid_nodes=self.show_grid_z_var.get(),
            )
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc))

    def _visible_contours(self) -> list[ContourLine]:
        contours: list[ContourLine] = []
        if self.show_grid_contours_var.get():
            contours.extend(self.smooth_grid_contours if self.show_smooth_var.get() and self.smooth_grid_contours else self.grid_contours)
        if self.show_tin_contours_var.get():
            contours.extend(self.smooth_tin_contours if self.show_smooth_var.get() and self.smooth_tin_contours else self.tin_contours)
        return contours

    def redraw(self) -> None:
        if not hasattr(self, "canvas"):
            return
        self.canvas.delete("all")
        width = max(200, self.canvas.winfo_width())
        height = max(200, self.canvas.winfo_height())
        self.transform = ViewTransform(padded_bbox(self.bbox) if self.bbox else (-1.0, 1.0, -1.0, 1.0), width, height)
        if self.topology and self.show_polygons_var.get():
            for polygon in self.topology.polygons:
                self._polygon(polygon_points(self.topology, polygon), fill=polygon.fill_color, outline="#777777")
        if self.grid and self.show_grid_var.get():
            self._draw_grid_canvas(self.grid)
        if self.bbox:
            self._draw_bbox_canvas(self.bbox)
        if self.hull and self.show_hull_var.get():
            pts = [(p.x, p.y) for p in self.hull] + [(self.hull[0].x, self.hull[0].y)]
            self._polyline(pts, "#009688", 3)
        if self.triangles and self.show_tin_var.get():
            for tri in self.triangles:
                pts = [(tri.a.x, tri.a.y), (tri.b.x, tri.b.y), (tri.c.x, tri.c.y), (tri.a.x, tri.a.y)]
                self._polyline(pts, "#5d6d7e", 1)
                if self.show_tri_ids_var.get():
                    self._text(((tri.a.x + tri.b.x + tri.c.x) / 3, (tri.a.y + tri.b.y + tri.c.y) / 3), str(tri.id), "#34495e")
        if self.show_grid_contours_var.get():
            self._draw_contours_canvas(self.smooth_grid_contours if self.show_smooth_var.get() and self.smooth_grid_contours else self.grid_contours)
        if self.show_tin_contours_var.get():
            self._draw_contours_canvas(self.smooth_tin_contours if self.show_smooth_var.get() and self.smooth_tin_contours else self.tin_contours)
        if self.topology and self.show_topology_arcs_var.get():
            node_lookup = {node.node_id: node for node in self.topology.nodes}
            for arc in self.topology.arcs:
                a = node_lookup[arc.start_node_id]
                b = node_lookup[arc.end_node_id]
                self._line((a.x, a.y), (b.x, b.y), "#1f78b4" if arc.source_type == "contour" else "#444444", 1)
        if self.show_points_var.get():
            for p in self.points:
                self._circle((p.x, p.y), 4, "#d7191c")
                if self.show_names_var.get():
                    self._text((p.x, p.y), p.name, "#222222")

    def _screen(self, point):
        return self.transform.world_to_screen(point[0], point[1])

    def _line(self, a, b, fill="#333333", width=1):
        self.canvas.create_line(*self._screen(a), *self._screen(b), fill=fill, width=width)

    def _polyline(self, points, fill="#333333", width=1):
        if len(points) < 2:
            return
        coords = []
        for point in points:
            coords.extend(self._screen(point))
        self.canvas.create_line(*coords, fill=fill, width=width)

    def _polygon(self, points, fill, outline="#666666"):
        coords = []
        for point in points:
            coords.extend(self._screen(point))
        self.canvas.create_polygon(*coords, fill=fill, outline=outline)

    def _circle(self, point, radius, fill):
        x, y = self._screen(point)
        self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius, fill=fill, outline=fill)

    def _text(self, point, text, fill="#222222"):
        x, y = self._screen(point)
        self.canvas.create_text(x + 6, y - 8, text=text, anchor="w", fill=fill, font=("TkDefaultFont", 8))

    def _draw_bbox_canvas(self, bbox):
        xmin, xmax, ymin, ymax = bbox
        self._polyline([(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax), (xmin, ymin)], "#222222", 2)

    def _draw_grid_canvas(self, grid):
        for i in range(grid.nx + 1):
            self._polyline([(grid.nodes[j][i].x, grid.nodes[j][i].y) for j in range(grid.ny + 1)], "#cfd8dc", 1)
        for j in range(grid.ny + 1):
            self._polyline([(grid.nodes[j][i].x, grid.nodes[j][i].y) for i in range(grid.nx + 1)], "#cfd8dc", 1)
        if self.show_grid_z_var.get():
            for node in grid.iter_nodes():
                if node.i % max(1, grid.nx // 6) == 0 and node.j % max(1, grid.ny // 6) == 0:
                    self._text((node.x, node.y), f"{node.z:.0f}", "#455a64")

    def _draw_contours_canvas(self, contours):
        for contour in contours:
            color = "#2166ac" if contour.source == "grid" else "#b2182b"
            self._polyline(contour.points, color, 2)
            if self.show_contour_labels_var.get() and contour.points:
                self._text(contour.points[len(contour.points) // 2], f"{contour.level:g}", color)

    def _on_motion(self, event):
        x, y = self.transform.screen_to_world(event.x, event.y)
        z_text = ""
        if self.grid:
            nearest = min(self.grid.iter_nodes(), key=lambda node: (node.x - x) ** 2 + (node.y - y) ** 2)
            z_text = f", nearest z={nearest.z:.3f}"
        self.status_var.set(f"local=({x:.2f}, {y:.2f}), original=({self.origin_X + x:.2f}, {self.origin_Y + y:.2f}){z_text}")

    def _on_click(self, event):
        x, y = self.transform.screen_to_world(event.x, event.y)
        if self.topology and self.show_polygons_var.get():
            polygon = find_polygon_at(self.topology, (x, y))
            if polygon is not None:
                messagebox.showinfo(
                    "Polygon Query",
                    f"Polygon ID: {polygon.polygon_id}\nArea: {polygon.area:.3f}\nPerimeter: {polygon.perimeter:.3f}\nBoundary arcs: {polygon.boundary_arc_ids_with_direction}",
                )
                return
        if self.grid:
            self._grid_hit_test(event.x, event.y)

    def _grid_hit_test(self, screen_x: float, screen_y: float):
        assert self.grid is not None
        hit_i = None
        hit_j = None
        for i in range(self.grid.nx + 1):
            sx, _ = self.transform.world_to_screen(self.grid.nodes[0][i].x, self.grid.nodes[0][i].y)
            if abs(screen_x - sx) <= 5:
                hit_i = i
                break
        for j in range(self.grid.ny + 1):
            _, sy = self.transform.world_to_screen(self.grid.nodes[j][0].x, self.grid.nodes[j][0].y)
            if abs(screen_y - sy) <= 5:
                hit_j = j
                break
        if hit_i is not None:
            self.selected_grid_i = hit_i
        if hit_j is not None:
            self.selected_grid_j = hit_j
        if self.selected_grid_i is not None and self.selected_grid_j is not None:
            node = self.grid.node_at(self.selected_grid_i, self.selected_grid_j)
            messagebox.showinfo(
                "Grid Intersection",
                f"Grid index: ({node.i}, {node.j})\n"
                f"Local coordinate: ({node.x:.3f}, {node.y:.3f})\n"
                f"Original coordinate: ({node.X:.3f}, {node.Y:.3f})\n"
                f"Interpolated z: {node.z:.6f}\n"
                f"Interpolation method: {self.grid.method}",
            )
            self.selected_grid_i = None
            self.selected_grid_j = None


def run_app() -> None:
    app = GISApp()
    app.mainloop()
