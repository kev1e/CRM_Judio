import type { Project } from "@crm/contracts";

import { buildDiagram, type Named } from "@/lib/project-zones";

/** One colour per department, in the order the departments are drawn (r g b). */
export const DEPARTMENT_COLORS = [
  "139 92 246",
  "236 72 153",
  "59 130 246",
  "99 102 241",
  "20 184 166",
  "245 158 11",
  "34 197 94",
  "239 68 68",
];

export function departmentColor(position: number): string {
  return DEPARTMENT_COLORS[position % DEPARTMENT_COLORS.length] ?? "139 92 246";
}

export type MapPerson = Named & {
  department: Named;
  /** Names of the zones the person works in; a star marks the ones they answer for. */
  zones: { name: string; is_responsible: boolean }[];
};

export type MapDepartment = Named & { position: number; people: Named[] };

/** People of several departments working together: the zones they share. */
export type Intersection = {
  key: string;
  departments: MapDepartment[];
  people: Named[];
  zones: string[];
};

export type ParticipationMap = {
  departments: MapDepartment[];
  intersections: Intersection[];
  people: MapPerson[];
};

/**
 * Who takes part in a project, from which department, and where departments
 * work together. An overlap of circles is not drawn by hand: it is the zones of
 * responsibility in which people of those departments stand side by side.
 */
export function buildMap(project: Project): ParticipationMap {
  const diagram = buildDiagram(project);
  const departments: MapDepartment[] = diagram.departments.map((department, position) => ({
    ...department,
    position,
    people: project.members
      .filter((member) => member.department.id === department.id)
      .map((member) => member.user),
  }));
  const byId = new Map(departments.map((department) => [department.id, department]));

  const intersections = diagram.regions
    .filter((region) => region.departments.length > 1)
    .map((region) => {
      const people = new Map<string, Named>();
      for (const zone of region.zones) {
        for (const one of zone.people) {
          people.set(one.id, { id: one.id, name: one.name });
        }
      }
      return {
        key: region.key,
        departments: region.departments.flatMap((d) => byId.get(d.id) ?? []),
        people: [...people.values()],
        zones: region.zones.map((zone) => zone.name),
      };
    })
    .sort((a, b) => a.departments.length - b.departments.length);

  const people = project.members.map((member) => ({
    ...member.user,
    department: member.department,
    zones: project.zones.flatMap((zone) => {
      const link = zone.members.find((m) => m.user.id === member.user.id);
      return link ? [{ name: zone.name, is_responsible: link.is_responsible }] : [];
    }),
  }));
  return { departments, intersections, people };
}

export type Point = { x: number; y: number };

export type Layout = {
  radius: number;
  /** Centre of every department's circle, in the order of the departments. */
  centers: Point[];
  /** Where a department's name and people are written: pushed outwards. */
  labels: Point[];
};

/**
 * Circles for any number of departments, around the point (0, 0): one in the
 * middle, two side by side, three and more evenly on a ring so that each
 * overlaps its neighbours and all of them meet in the middle.
 */
export function layout(count: number): Layout {
  if (count <= 1) {
    return { radius: 170, centers: [{ x: 0, y: 0 }], labels: [{ x: 0, y: 0 }] };
  }
  if (count === 2) {
    const radius = 170;
    return {
      radius,
      centers: [
        { x: -radius * 0.62, y: 0 },
        { x: radius * 0.62, y: 0 },
      ],
      labels: [
        { x: -radius * 1.05, y: 0 },
        { x: radius * 1.05, y: 0 },
      ],
    };
  }
  // The more circles, the smaller each: the picture keeps its size.
  const radius = count <= 4 ? 150 : Math.max(95, 150 - (count - 4) * 14);
  const ring = radius * (count === 3 ? 0.72 : 0.88);
  const centers: Point[] = [];
  const labels: Point[] = [];
  for (let at = 0; at < count; at += 1) {
    const angle = -Math.PI / 2 + (2 * Math.PI * at) / count;
    centers.push({ x: ring * Math.cos(angle), y: ring * Math.sin(angle) });
    labels.push({
      x: (ring + radius * 0.42) * Math.cos(angle),
      y: (ring + radius * 0.42) * Math.sin(angle),
    });
  }
  return { radius, centers, labels };
}

/**
 * Where the number of an overlap is written. Two neighbouring circles have a
 * place of their own between them; every other combination (three and more
 * departments, or two that are not neighbours) meets in the middle.
 */
export function badgePlace(positions: number[], count: number, shape: Layout): Point | "middle" {
  if (count === 2) {
    return { x: 0, y: 0 };
  }
  const [a, b] = positions;
  if (positions.length !== 2 || a === undefined || b === undefined) {
    return "middle";
  }
  const gap = Math.abs(a - b);
  if (gap !== 1 && gap !== count - 1) {
    return "middle";
  }
  const first = shape.centers[a];
  const second = shape.centers[b];
  if (!first || !second) {
    return "middle";
  }
  const mid = { x: (first.x + second.x) / 2, y: (first.y + second.y) / 2 };
  const length = Math.hypot(mid.x, mid.y) || 1;
  // Pushed a little outwards, so it does not sit on the middle one.
  const distance = Math.max(length, shape.radius * 0.55);
  return { x: (mid.x / length) * distance, y: (mid.y / length) * distance };
}

/**
 * Which place on the ring each department takes (index = department's position,
 * value = place). Departments that share the most people are put next to each
 * other, so their overlap can be drawn between them and not in the middle.
 */
export function ringOrder(count: number, intersections: Intersection[]): number[] {
  const identity = Array.from({ length: count }, (_, at) => at);
  if (count < 4 || count > 8) {
    return identity; // up to three are all neighbours; beyond eight it is not worth the search
  }
  const pairs = intersections
    .filter((i) => i.departments.length === 2)
    .map((i) => ({
      a: i.departments[0]?.position ?? 0,
      b: i.departments[1]?.position ?? 0,
      weight: i.people.length,
    }));
  let best = identity;
  let bestScore = -1;
  // The first department stays on top; the rest are tried in every order.
  const rest = identity.slice(1);
  const visit = (order: number[], left: number[]) => {
    if (left.length === 0) {
      const place = new Array<number>(count).fill(0);
      order.forEach((department, at) => {
        place[department] = at;
      });
      const score = pairs.reduce((sum, pair) => {
        const gap = Math.abs((place[pair.a] ?? 0) - (place[pair.b] ?? 0));
        return sum + (gap === 1 || gap === count - 1 ? pair.weight : 0);
      }, 0);
      if (score > bestScore) {
        bestScore = score;
        best = place;
      }
      return;
    }
    for (const next of left) {
      visit(
        [...order, next],
        left.filter((one) => one !== next),
      );
    }
  };
  visit([0], rest);
  return best;
}
