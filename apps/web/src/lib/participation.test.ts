import type { Project } from "@crm/contracts";
import { describe, expect, it } from "vitest";

import { badgePlace, buildMap, type Intersection, layout, ringOrder } from "./participation";

const sales = { id: "d-sales", name: "Продажи" };
const support = { id: "d-support", name: "Поддержка" };
const design = { id: "d-design", name: "Дизайн" };
const anna = { id: "u-anna", name: "Анна" };
const boris = { id: "u-boris", name: "Борис" };
const vera = { id: "u-vera", name: "Вера" };
const dina = { id: "u-dina", name: "Дина" };

const project: Project = {
  id: "p-1",
  name: "Запуск",
  departments: [sales],
  is_active: true,
  members: [
    { user: anna, department: sales, is_active: true },
    { user: boris, department: sales, is_active: true },
    { user: vera, department: support, is_active: true },
    { user: dina, department: design, is_active: true },
  ],
  zones: [
    {
      id: "z-1",
      name: "Договоры",
      members: [
        { user: anna, is_responsible: true },
        { user: vera, is_responsible: false },
      ],
    },
    {
      id: "z-2",
      name: "Приёмка",
      members: [
        { user: anna, is_responsible: false },
        { user: vera, is_responsible: true },
      ],
    },
    {
      id: "z-3",
      name: "Запуск",
      members: [
        { user: boris, is_responsible: true },
        { user: vera, is_responsible: false },
        { user: dina, is_responsible: false },
      ],
    },
  ],
  pending_invitations: [],
  can_manage: true,
};

describe("buildMap", () => {
  it("counts every participant in the department they take part from", () => {
    const map = buildMap(project);

    expect(map.departments.map((d) => [d.name, d.people.length])).toEqual([
      ["Продажи", 2], // the project's own department comes first
      ["Дизайн", 1],
      ["Поддержка", 1],
    ]);
  });

  it("makes an overlap out of the zones departments share", () => {
    const map = buildMap(project);

    expect(
      map.intersections.map((i) => [
        i.departments.map((d) => d.name).join(" + "),
        i.people.map((p) => p.name),
        i.zones,
      ]),
    ).toEqual([
      // One person in two shared zones is counted once.
      ["Продажи + Поддержка", ["Анна", "Вера"], ["Договоры", "Приёмка"]],
      ["Продажи + Дизайн + Поддержка", ["Борис", "Вера", "Дина"], ["Запуск"]],
    ]);
    expect(map.people.find((p) => p.id === "u-vera")?.zones).toEqual([
      { name: "Договоры", is_responsible: false },
      { name: "Приёмка", is_responsible: true },
      { name: "Запуск", is_responsible: false },
    ]);
  });
});

describe("layout", () => {
  it.each([1, 2, 3, 4, 5, 7])("places %i circles so that neighbours overlap", (count) => {
    const shape = layout(count);

    expect(shape.centers).toHaveLength(count);
    for (let at = 0; at < count && count > 1; at += 1) {
      const a = shape.centers[at];
      const b = shape.centers[(at + 1) % count];
      expect(Math.hypot((a?.x ?? 0) - (b?.x ?? 0), (a?.y ?? 0) - (b?.y ?? 0))).toBeLessThan(
        shape.radius * 2,
      );
      // Every circle reaches the middle.
      expect(Math.hypot(a?.x ?? 0, a?.y ?? 0)).toBeLessThan(shape.radius);
    }
  });

  it("writes neighbours' numbers between them and the rest in the middle", () => {
    const shape = layout(4);

    expect(badgePlace([0, 1], 4, shape)).not.toBe("middle");
    expect(badgePlace([3, 0], 4, shape)).not.toBe("middle"); // the ring closes
    expect(badgePlace([0, 2], 4, shape)).toBe("middle"); // opposite circles
    expect(badgePlace([0, 1, 2], 4, shape)).toBe("middle");
  });
});

describe("ringOrder", () => {
  function pair(a: number, b: number, people: number): Intersection {
    const department = (position: number) => ({
      id: `d${position}`,
      name: "",
      position,
      people: [],
    });
    return {
      key: `${a}+${b}`,
      departments: [department(a), department(b)],
      people: Array.from({ length: people }, (_, at) => ({ id: `p${at}`, name: "" })),
      zones: [],
    };
  }

  it("puts departments that work together next to each other", () => {
    // 0 works with 2, and 2 with 1: in the plain order 0 and 2 would be opposite.
    const place = ringOrder(4, [pair(0, 2, 3), pair(1, 2, 2)]);

    const gap = (a: number, b: number) => Math.abs((place[a] ?? 0) - (place[b] ?? 0));
    expect(place[0]).toBe(0); // the project's own department stays on top
    expect([1, 3]).toContain(gap(0, 2));
    expect([1, 3]).toContain(gap(1, 2));
    expect([...place].sort()).toEqual([0, 1, 2, 3]);
  });

  it("leaves up to three departments as they are", () => {
    expect(ringOrder(3, [pair(0, 2, 5)])).toEqual([0, 1, 2]);
  });
});
