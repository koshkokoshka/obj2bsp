import argparse
import math
import time


class Vector:
    def __init__(self, x: float, y: float, z: float):
        self.x = x
        self.y = y
        self.z = z

    def __repr__(self):
        return f"Vector({self.x}, {self.y}, {self.z})"

    def __add__(self, other):
        return Vector(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other):
        return Vector(self.x - other.x, self.y - other.y, self.z - other.z)

    def __mul__(self, value):
        return Vector(self.x * value, self.y * value, self.z * value)

    def __truediv__(self, value):
        return self * (1.0 / value)

    def dot(self, other):
        return self.x * other.x + self.y * other.y + self.z * other.z

    @property
    def length_squared(self):
        return self.x**2 + self.y**2 + self.z**2

    @property
    def length(self):
        return math.sqrt(self.length_squared)

    def normalized(self):
        length = self.length
        return self if length == 0 else self / length

def lerp(a: Vector, b: Vector, t: float) -> Vector:
    return a + (b - a) * t


class Plane:
    def __init__(self, normal: Vector, d: float):
        self.normal = normal
        self.d = d

    def signed_distance(self, p: Vector):
        return self.normal.dot(p) - self.d


class Polygon:
    def __init__(self, points: list[Vector], normal: Vector):
        if len(points) < 3:
            raise ValueError(f"Invalid number of points: {len(points)}")

        self.points = points
        self.plane = Plane(normal, normal.dot(points[0]))


def load_obj(file_path: str) -> list[Polygon]:
    # Parse .obj file
    vertices: list[Vector] = []
    indices: list[list[int]] = []
    with open(file_path, 'r') as f:
        for line in f:
            if line.startswith('v '):
                _, x, y, z = line.strip().split()
                vertices.append(Vector(float(x), -float(y), -float(z)))
            elif line.startswith('f '):
                indices.append([int(i.split('/')[0])-1 for i in line.split()[1:]])

    # Prebuilt polygons list
    polys: list[Polygon] = []
    for face in indices:
        points = []
        for p in face:
            points.append(vertices[p])

        normal = Vector(0, 0, 0)
        for i in range(len(points)):
            p1 = points[i]
            p2 = points[(i + 1) % len(points)]
            normal.x += (p1.y - p2.y) * (p1.z + p2.z)
            normal.y += (p1.z - p2.z) * (p1.x + p2.x)
            normal.z += (p1.x - p2.x) * (p1.y + p2.y)

        polys.append(Polygon(points, normal.normalized()))

    return polys


COPLANAR = 0
BACK = -1
FRONT = 1
SPANNING = 2

def classify_polygon(plane: Plane, poly: Polygon, epsilon=1e-4):
    has_front = False
    has_back  = False
    for p in poly.points:
        d = plane.signed_distance(p)
        if   d >  epsilon: has_front = True
        elif d < -epsilon: has_back  = True
        if has_front and has_back: return SPANNING
    if has_front: return FRONT
    if has_back:  return BACK
    return COPLANAR

def split_polygon(poly: Polygon, plane: Plane, epsilon=1e-4):
    front = []
    back = []

    for i in range(len(poly.points)):
        p1 = poly.points[i]
        p2 = poly.points[(i + 1) % len(poly.points)]

        d1 = plane.signed_distance(p1)
        d2 = plane.signed_distance(p2)

        if d1 >= -epsilon: front.append(p1)
        if d1 <=  epsilon: back.append(p1)

        if (d1 > epsilon and d2 < -epsilon) or (d1 < -epsilon and d2 > epsilon):
            p = lerp(p1, p2, d1 / (d1 - d2))
            front.append(p)
            back.append(p)

    return Polygon(front, poly.plane.normal), Polygon(back, poly.plane.normal)


class BSPNode:
    def __init__(self):
        self.plane = None
        self.front = -1
        self.back = -1

def select_best_plane(polys: list[Polygon], minimize_splits=8.0):
    best_plane = polys[0].plane
    best_score = float('inf')

    for i, poly in enumerate(polys):

        print(f'Progress: {i+1} / {len(polys)}', end='\r')

        splits = 0
        front = 0
        back = 0
        for j, other in enumerate(polys):
            if j == i:
                continue  # skip self

            c = classify_polygon(poly.plane, other)
            if c == SPANNING:
                splits += 1
            elif c == FRONT:
                front += 1
            elif c == BACK:
                back += 1

            if (splits * minimize_splits) >= best_score:
                break  # early exit - current splits already exceed best score, even without balance

        balance = abs(front - back)  # balance means space divided more evenly
        score = (splits * minimize_splits) + balance
        if score < best_score:
            best_score = score
            best_plane = poly.plane

    return best_plane

def build_bsp(polys: list[Polygon]) -> list[BSPNode]:
    nodes = []
    queue = []

    def push_node(polys: list[Polygon]) -> int:
        if not polys:
            return 0  # leaf
        node = BSPNode()
        nodes.append(node)
        queue.append((node, polys))
        return len(nodes)-1

    push_node(polys)  # root node

    while queue:
        node, polys = queue.pop()

        # Select plane
        node.plane = select_best_plane(polys)

        # Sort polys
        front: list[Polygon] = []
        back: list[Polygon] = []
        for p in polys:
            c = classify_polygon(node.plane, p)
            if c == FRONT:
                front.append(p)
            elif c == BACK:
                back.append(p)
            elif c == SPANNING:
                f, b = split_polygon(p, node.plane)
                if f: front.append(f)
                if b: back.append(b)

        # Continue build branches recursively
        node.front = push_node(front)
        node.back = push_node(back)

    return nodes


def get_tree_depth(nodes: list[BSPNode]) -> int:
    max_depth = 0
    stack = [(0, 1)]  # (node_index, depth)
    while stack:
        i, depth = stack.pop()
        max_depth = max(max_depth, depth)
        node = nodes[i]
        if node.front != 0: stack.append((node.front, depth+1))
        if node.back  != 0: stack.append((node.back,  depth+1))
    return max_depth


def save_bsp(nodes: list[BSPNode], path: str):
    def sn(number, digits):  # stringify_number
        return (f"{round(number, digits):f}"
                .rstrip('0')   # Remove trailing zeroes
                .rstrip('.'))  # Remove redundant dot
    with open(path, "w") as f:
        for i, n in enumerate(nodes):
            p = n.plane
            f.write(f'{sn(p.normal.x, 4)} {sn(p.normal.y, 4)} {sn(p.normal.z, 4)} {sn(p.d, 4)} {n.front} {n.back}\n')


def save_mermaid(nodes: list[BSPNode], path: str):
    with open(path, "w", encoding="utf-8") as f:
        f.write("```mermaid\n")
        f.write("graph TD\n")
        f.write('\tclassDef e fill:#00ff00\n')
        f.write('\tclassDef s fill:#ff0000\n')
        for i, node in enumerate(nodes):
            f.write(f'\t{i}(( ))\n')

            if node.back:
                f.write(f'\t{i} --- {node.back}\n')
            else:
                f.write(f'\t{i} --- b{i}\n')
                f.write(f'\tb{i}(( ))\n')
                f.write(f'\tclass b{i} s\n')

            if node.front:
                f.write(f'\t{i} --- {node.front}\n')
            else:
                f.write(f'\t{i} --- f{i}\n')
                f.write(f'\tf{i}(( ))\n')
                f.write(f'\tclass f{i} e\n')
        f.write("```")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('input', help='Input .obj file')
    parser.add_argument('-o', '--output', help='Output .bsp file')
    parser.add_argument('--visualize', action='store_true', help='Generate a Mermaid diagram of the BSP tree')
    args = parser.parse_args()

    # Load .obj
    polys = load_obj(args.input)

    # Build BSP
    print('Building BSP...')
    start_time = time.perf_counter()
    nodes = build_bsp(polys)
    end_time = time.perf_counter()
    print(f"Done in {end_time - start_time:.4f} seconds")
    print(f"- Nodes: {len(nodes)}")
    print(f"- Depth: {get_tree_depth(nodes)}")

    # Write nodes to .bsp
    bsp_path = args.output if args.output else args.input.rstrip('.obj')+'.bsp'
    save_bsp(nodes, bsp_path)

    # (Debug) Write .bsp -> .md
    save_mermaid(nodes, bsp_path+'.md')
    print(f'(Debug) Saving {bsp_path+'.md'} (Mermaid)...')

if __name__ == "__main__":
    main()
