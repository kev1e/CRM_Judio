"use client";

import type { Project } from "@crm/contracts";
import { useTranslations } from "next-intl";
import { type PointerEvent, useEffect, useMemo, useRef, useState } from "react";

import { Avatar } from "@/components/avatar";
import { Icon } from "@/components/icons";
import {
  badgePlace,
  buildMap,
  departmentColor,
  type Intersection,
  layout,
  type MapDepartment,
  ringOrder,
} from "@/lib/participation";
import type { Named } from "@/lib/project-zones";

type View = "euler" | "board" | "list";
const VIEWS: readonly View[] = ["euler", "board", "list"];
const ZOOM_STEPS = [33, 40, 50, 67, 80, 100, 125, 150, 200];

const iconButton =
  "inline-flex size-10 shrink-0 items-center justify-center rounded-xl border border-border bg-background hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-50";
const panelClass = "rounded-2xl border border-border bg-background p-4 shadow-(--shadow-card)";

function Faces({ people, max = 4 }: { people: Named[]; max?: number }) {
  const shown = people.slice(0, max);
  return (
    <span className="flex items-center -space-x-1.5">
      {shown.map((one) => (
        <span key={one.id} title={one.name} className="rounded-full ring-2 ring-background">
          <Avatar name={one.name} userId={one.id} className="size-7 text-[10px]" />
        </span>
      ))}
      {people.length > shown.length ? (
        <span className="inline-flex h-7 min-w-7 items-center justify-center rounded-full bg-background px-1.5 text-xs font-medium ring-2 ring-background">
          +{people.length - shown.length}
        </span>
      ) : null}
    </span>
  );
}

function Dot({ departments }: { departments: MapDepartment[] }) {
  return (
    <span aria-hidden="true" className="flex shrink-0 -space-x-2">
      {departments.slice(0, 3).map((department) => (
        <span
          key={department.id}
          className="size-4 rounded-full"
          style={{ backgroundColor: `rgb(${departmentColor(department.position)} / 0.45)` }}
        />
      ))}
    </span>
  );
}

/**
 * The participation map: for a chosen project, which departments take part,
 * who comes from each, and where they work together. Read-only — the project
 * itself is changed on the Projects screen.
 */
export function ParticipationMap({
  projects,
  initialProjectId,
  canCreate,
}: {
  projects: Project[];
  initialProjectId?: string;
  /** Whether to offer "create a project" (it leads to the Projects screen). */
  canCreate: boolean;
}) {
  const t = useTranslations("participation");
  const [projectId, setProjectId] = useState(
    projects.some((p) => p.id === initialProjectId) ? initialProjectId : projects[0]?.id,
  );
  const [view, setView] = useState<View>("euler");
  const [picking, setPicking] = useState(false);
  const [query, setQuery] = useState("");
  const [menu, setMenu] = useState(false);
  const [zoom, setZoom] = useState(100);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const [open, setOpen] = useState<string | null>(null);
  const drag = useRef<{ x: number; y: number; left: number; top: number } | null>(null);
  const stage = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLDivElement>(null);
  const picker = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const project = projects.find((p) => p.id === projectId);
  const map = useMemo(() => (project ? buildMap(project) : null), [project]);

  // The chosen project is part of the address, so the map can be sent as a link.
  useEffect(() => {
    const url = new URL(window.location.href);
    if (projectId) {
      url.searchParams.set("project", projectId);
    }
    window.history.replaceState(null, "", url);
  }, [projectId]);

  // A click elsewhere or Escape closes whatever is dropped down.
  useEffect(() => {
    if (!picking && !menu) {
      return;
    }
    function close(event: Event) {
      const target = event.target as Node;
      if (event instanceof KeyboardEvent ? event.key === "Escape" : true) {
        if (event instanceof KeyboardEvent || !picker.current?.contains(target)) {
          setPicking(false);
        }
        if (event instanceof KeyboardEvent || !menuRef.current?.contains(target)) {
          setMenu(false);
        }
      }
    }
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", close);
    };
  }, [picking, menu]);

  // A phone is narrower than the figure: it opens at the scale that shows it whole.
  useEffect(() => {
    const box = canvas.current;
    if (!box || typeof ResizeObserver === "undefined") {
      return;
    }
    // The observer reports the size once it is known; only that first report counts.
    let measured = false;
    const observer = new ResizeObserver(() => {
      if (measured) {
        return;
      }
      measured = true;
      const scale = fitting();
      if (scale < 100) {
        setZoom(scale);
      }
    });
    observer.observe(box);
    return () => observer.disconnect();
    // Only when another project or another view is opened.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, view]);

  function choose(id: string) {
    setProjectId(id);
    setPicking(false);
    setQuery("");
    setOpen(null);
    setOffset({ x: 0, y: 0 });
  }

  function step(by: 1 | -1) {
    const at = projects.findIndex((p) => p.id === projectId);
    const next = projects[(at + by + projects.length) % projects.length];
    if (next) {
      choose(next.id);
    }
  }

  function zoomBy(by: 1 | -1) {
    setZoom((current) => {
      const at = ZOOM_STEPS.indexOf(current);
      return ZOOM_STEPS[Math.min(ZOOM_STEPS.length - 1, Math.max(0, at + by))] ?? current;
    });
  }

  /** The largest scale, up to 100%, at which the whole figure fits the width. */
  function fitting(): number {
    const width = canvas.current?.clientWidth ?? 0;
    if (!map || width === 0) {
      return 100;
    }
    const figure = layout(map.departments.length);
    const need =
      2 *
      Math.max(
        figure.radius,
        ...figure.centers.map((center) => Math.abs(center.x) + figure.radius),
      );
    const fits = ZOOM_STEPS.filter((one) => one <= 100 && (need * one) / 100 <= width - 16);
    return fits[fits.length - 1] ?? ZOOM_STEPS[0] ?? 100;
  }

  function fit() {
    setZoom(fitting());
    setOffset({ x: 0, y: 0 });
  }

  function onPointerDown(event: PointerEvent<HTMLDivElement>) {
    if ((event.target as HTMLElement).closest("button, a")) {
      return;
    }
    drag.current = { x: event.clientX, y: event.clientY, left: offset.x, top: offset.y };
    event.currentTarget.setPointerCapture?.(event.pointerId);
  }

  function onPointerMove(event: PointerEvent<HTMLDivElement>) {
    const from = drag.current;
    if (from) {
      setOffset({ x: from.left + event.clientX - from.x, y: from.top + event.clientY - from.y });
    }
  }

  function fullscreen() {
    const node = stage.current;
    if (!node) {
      return;
    }
    if (document.fullscreenElement) {
      void document.exitFullscreen();
    } else {
      void node.requestFullscreen?.();
    }
  }

  function names(intersection: Intersection): string {
    return intersection.departments.length === map?.departments.length &&
      intersection.departments.length > 2
      ? t("allDepartments")
      : intersection.departments.map((d) => d.name).join(" + ");
  }

  if (!project || !map) {
    return (
      <div className="flex flex-col gap-4 p-5">
        <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
        <p className="text-muted-foreground">{t("noProjects")}</p>
        {canCreate ? (
          <a href="/projects" className="text-sm text-primary underline underline-offset-4">
            {t("createProject")}
          </a>
        ) : null}
      </div>
    );
  }

  const found = projects.filter((p) => p.name.toLowerCase().includes(query.trim().toLowerCase()));
  const everybody = project.members.map((member) => member.user);
  const shape = layout(map.departments.length);
  // Departments that work together most stand next to each other on the ring.
  const place = ringOrder(map.departments.length, map.intersections);
  const places = (intersection: Intersection) =>
    intersection.departments.map((d) => place[d.position] ?? d.position);
  const middle = map.intersections.filter(
    (i) => badgePlace(places(i), map.departments.length, shape) === "middle",
  );
  const inMiddle = new Set(middle.flatMap((i) => i.people.map((p) => p.id))).size;

  function euler() {
    if (!map) {
      return null;
    }
    const size = shape.radius * 2;
    return (
      <div
        role="img"
        aria-label={t("eulerLabel", { name: project?.name ?? "" })}
        className="absolute top-1/2 left-1/2 size-0"
        style={{
          transform: `translate(${offset.x}px, ${offset.y}px) scale(${zoom / 100})`,
        }}
      >
        {map.departments.map((department, at) => {
          const center = shape.centers[place[at] ?? at] ?? { x: 0, y: 0 };
          const rgb = departmentColor(department.position);
          return (
            <div
              key={department.id}
              className="absolute rounded-full border"
              style={{
                left: center.x - shape.radius,
                top: center.y - shape.radius,
                width: size,
                height: size,
                backgroundColor: `rgb(${rgb} / 0.16)`,
                borderColor: `rgb(${rgb} / 0.35)`,
              }}
            />
          );
        })}
        {map.departments.map((department, at) => {
          const label = shape.labels[place[at] ?? at] ?? { x: 0, y: 0 };
          return (
            <div
              key={department.id}
              className="absolute flex w-44 -translate-x-1/2 -translate-y-1/2 flex-col items-center gap-1 text-center"
              style={{ left: label.x, top: label.y }}
            >
              <span className="text-base leading-tight font-semibold">{department.name}</span>
              <span className="text-xs text-muted-foreground">
                {t("people", { count: department.people.length })}
              </span>
              <Faces people={department.people} />
            </div>
          );
        })}
        {map.intersections.map((intersection) => {
          const spot = badgePlace(places(intersection), map.departments.length, shape);
          if (spot === "middle") {
            return null;
          }
          return (
            <span
              key={intersection.key}
              title={names(intersection)}
              className="absolute flex -translate-x-1/2 -translate-y-1/2 items-center gap-1 text-sm font-semibold"
              style={{ left: spot.x, top: spot.y }}
            >
              <Icon name="people" className="size-4 text-muted-foreground" />
              {intersection.people.length}
            </span>
          );
        })}
        {inMiddle > 0 ? (
          <span
            title={middle.map(names).join(", ")}
            className="absolute flex -translate-x-1/2 -translate-y-1/2 items-center gap-1 rounded-full bg-background/80 px-2 py-0.5 text-sm font-semibold"
            style={{ left: 0, top: 0 }}
          >
            <Icon name="people" className="size-4 text-muted-foreground" />
            {inMiddle}
          </span>
        ) : null}
      </div>
    );
  }

  return (
    <div className="flex min-h-[calc(100dvh-2rem)] flex-col gap-4 p-5">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-4">
        <div className="flex flex-col gap-1">
          <div className="flex items-center gap-3">
            <a href="/projects" aria-label={t("back")} className={`${iconButton} border-0`}>
              <Icon name="back" className="size-5" />
            </a>
            <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
          </div>
          <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
        </div>
        <div className="flex items-center gap-3">
          <Faces people={everybody} max={3} />
          <div ref={menuRef} className="relative">
            <button
              type="button"
              aria-label={t("more")}
              aria-haspopup="menu"
              aria-expanded={menu}
              onClick={() => setMenu((current) => !current)}
              className={iconButton}
            >
              <Icon name="more" className="size-5" />
            </button>
            {menu ? (
              <div
                role="menu"
                className="absolute right-0 z-20 mt-2 flex w-60 flex-col rounded-xl border border-border bg-background p-1.5 shadow-xl"
              >
                <a
                  role="menuitem"
                  href={`/projects#project-${project.id}`}
                  className="rounded-lg px-3 py-2 text-sm hover:bg-muted"
                >
                  {t("openProject")}
                </a>
                <a
                  role="menuitem"
                  href={`/projects#project-${project.id}`}
                  className="rounded-lg px-3 py-2 text-sm hover:bg-muted"
                >
                  {t("manageZones")}
                </a>
                <a
                  role="menuitem"
                  href="/structure"
                  className="rounded-lg px-3 py-2 text-sm hover:bg-muted"
                >
                  {t("openStructure")}
                </a>
              </div>
            ) : null}
          </div>
        </div>
      </header>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <div ref={picker} className="relative">
            <button
              type="button"
              aria-haspopup="listbox"
              aria-expanded={picking}
              aria-label={t("chooseProject")}
              onClick={() => setPicking((current) => !current)}
              className="flex h-10 w-72 max-w-[60vw] items-center gap-2.5 rounded-xl bg-muted px-3 text-sm font-medium hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <Icon name="layers" className="size-[18px]" />
              <span className="flex-1 truncate text-left">{project.name}</span>
              <Icon name="chevronDown" />
            </button>
            {picking ? (
              <div className="absolute left-0 z-20 mt-2 flex w-72 flex-col gap-1 rounded-2xl border border-border bg-background p-2 shadow-xl">
                <label className="flex h-9 items-center gap-2 rounded-lg border border-border px-2.5 text-sm">
                  <Icon name="search" className="size-4 text-muted-foreground" />
                  <input
                    autoFocus
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    placeholder={t("searchProject")}
                    aria-label={t("searchProject")}
                    className="min-w-0 flex-1 bg-transparent outline-none"
                  />
                </label>
                <ul
                  role="listbox"
                  aria-label={t("chooseProject")}
                  className="flex max-h-64 flex-col overflow-y-auto"
                >
                  {found.map((item) => (
                    <li key={item.id} role="option" aria-selected={item.id === project.id}>
                      <button
                        type="button"
                        onClick={() => choose(item.id)}
                        className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm hover:bg-muted ${item.id === project.id ? "bg-muted font-medium" : ""}`}
                      >
                        <Icon name="projects" />
                        <span className="flex-1 truncate">{item.name}</span>
                        {item.id === project.id ? (
                          <Icon name="checkMark" className="size-4 text-primary" />
                        ) : null}
                      </button>
                    </li>
                  ))}
                  {found.length === 0 ? (
                    <li className="px-2.5 py-2 text-sm text-muted-foreground">
                      {t("nothingFound")}
                    </li>
                  ) : null}
                </ul>
                {canCreate ? (
                  <a
                    href="/projects"
                    className="flex items-center gap-2.5 rounded-lg border-t border-border px-2.5 py-2 text-sm font-medium text-primary hover:bg-muted"
                  >
                    <Icon name="plus" />
                    {t("createProject")}
                  </a>
                ) : null}
              </div>
            ) : null}
          </div>
          <button
            type="button"
            aria-label={t("previous")}
            disabled={projects.length < 2}
            onClick={() => step(-1)}
            className={iconButton}
          >
            <Icon name="chevronLeft" />
          </button>
          <button
            type="button"
            aria-label={t("next")}
            disabled={projects.length < 2}
            onClick={() => step(1)}
            className={iconButton}
          >
            <Icon name="chevronRight" />
          </button>
        </div>
        <div className="flex items-center gap-2">
          <div role="tablist" aria-label={t("viewLabel")} className="flex rounded-xl bg-muted p-1">
            {VIEWS.map((item) => (
              <button
                key={item}
                type="button"
                role="tab"
                aria-selected={view === item}
                onClick={() => setView(item)}
                className={`h-8 rounded-lg px-4 text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring ${view === item ? "bg-background font-medium text-primary shadow-sm" : "text-muted-foreground hover:text-foreground"}`}
              >
                {t(`views.${item}`)}
              </button>
            ))}
          </div>
          <button
            type="button"
            aria-label={t("fullscreen")}
            onClick={fullscreen}
            className={iconButton}
          >
            <Icon name="expand" />
          </button>
        </div>
      </div>

      <div ref={stage} className="flex flex-1 flex-col gap-4 bg-background lg:flex-row">
        {view === "euler" ? (
          <div
            ref={canvas}
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={() => (drag.current = null)}
            onPointerLeave={() => (drag.current = null)}
            onWheel={(event) => {
              if (event.ctrlKey || event.metaKey) {
                zoomBy(event.deltaY < 0 ? 1 : -1);
              }
            }}
            className="relative min-h-[560px] flex-1 cursor-grab touch-none overflow-hidden rounded-2xl bg-surface active:cursor-grabbing"
          >
            {map.people.length === 0 ? (
              <p className="absolute inset-x-0 top-6 text-center text-sm text-muted-foreground">
                {t("nobody")}
              </p>
            ) : null}
            {euler()}
            <div className="absolute bottom-4 left-4 flex items-center gap-2">
              <div className="flex h-10 items-center rounded-xl border border-border bg-background">
                <button
                  type="button"
                  aria-label={t("zoomOut")}
                  disabled={zoom === ZOOM_STEPS[0]}
                  onClick={() => zoomBy(-1)}
                  className="inline-flex size-10 items-center justify-center rounded-xl hover:bg-muted disabled:opacity-40"
                >
                  <Icon name="minus" />
                </button>
                <output aria-label={t("zoom")} className="w-12 text-center text-sm tabular-nums">
                  {zoom}%
                </output>
                <button
                  type="button"
                  aria-label={t("zoomIn")}
                  disabled={zoom === ZOOM_STEPS[ZOOM_STEPS.length - 1]}
                  onClick={() => zoomBy(1)}
                  className="inline-flex size-10 items-center justify-center rounded-xl hover:bg-muted disabled:opacity-40"
                >
                  <Icon name="plus" />
                </button>
              </div>
              <button type="button" aria-label={t("fit")} onClick={fit} className={iconButton}>
                <Icon name="fit" />
              </button>
            </div>
          </div>
        ) : view === "board" ? (
          <div className="flex min-h-[560px] flex-1 items-start gap-3 overflow-x-auto rounded-2xl bg-surface p-3">
            {map.departments.map((department) => (
              <section
                key={department.id}
                aria-label={department.name}
                className="flex w-64 shrink-0 flex-col gap-2 rounded-xl p-2.5"
                style={{ backgroundColor: `rgb(${departmentColor(department.position)} / 0.13)` }}
              >
                <h2 className="flex items-center justify-between px-1 text-sm font-semibold">
                  {department.name}
                  <span className="font-normal text-muted-foreground">
                    {department.people.length}
                  </span>
                </h2>
                {map.people
                  .filter((one) => one.department.id === department.id)
                  .map((one) => (
                    <div
                      key={one.id}
                      className="flex flex-col gap-2 rounded-xl bg-card p-3 text-sm shadow-(--shadow-card)"
                    >
                      <span className="flex items-center gap-2 font-medium">
                        <Avatar name={one.name} userId={one.id} />
                        {one.name}
                      </span>
                      <span className="flex flex-wrap gap-1.5">
                        {one.zones.length === 0 ? (
                          <span className="text-xs text-muted-foreground">{t("noZone")}</span>
                        ) : (
                          one.zones.map((zone) => (
                            <span
                              key={zone.name}
                              className="chip"
                              data-tone={zone.is_responsible ? "blue" : undefined}
                            >
                              {zone.name}
                            </span>
                          ))
                        )}
                      </span>
                    </div>
                  ))}
              </section>
            ))}
          </div>
        ) : (
          <div className="min-h-[560px] flex-1 overflow-x-auto rounded-2xl bg-surface p-3">
            <table className="w-full text-left text-sm">
              <thead className="text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 font-medium">{t("columns.person")}</th>
                  <th className="px-3 py-2 font-medium">{t("columns.department")}</th>
                  <th className="px-3 py-2 font-medium">{t("columns.zones")}</th>
                </tr>
              </thead>
              <tbody>
                {map.people.map((one) => (
                  <tr key={one.id} className="border-t border-border">
                    <td className="px-3 py-2">
                      <span className="flex items-center gap-2">
                        <Avatar name={one.name} userId={one.id} />
                        {one.name}
                      </span>
                    </td>
                    <td className="px-3 py-2">{one.department.name}</td>
                    <td className="px-3 py-2">
                      {one.zones.length === 0
                        ? t("noZone")
                        : one.zones
                            .map((zone) =>
                              zone.is_responsible
                                ? t("responsibleFor", { name: zone.name })
                                : zone.name,
                            )
                            .join(", ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <aside className={`${panelClass} flex w-full shrink-0 flex-col gap-4 self-start lg:w-80`}>
          <section aria-labelledby="map-people" className="flex flex-col gap-2">
            <h2 className="flex items-center justify-between text-sm font-semibold">
              <span id="map-people">{t("participants")}</span>
              <span>{map.people.length}</span>
            </h2>
            <ul className="flex flex-col gap-1.5">
              {map.departments.map((department) => {
                const key = `d:${department.id}`;
                return (
                  <li key={department.id} className="rounded-xl border border-border">
                    <button
                      type="button"
                      aria-expanded={open === key}
                      onClick={() => setOpen(open === key ? null : key)}
                      className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                    >
                      <Dot departments={[department]} />
                      <span className="flex-1 truncate text-left">{department.name}</span>
                      <span className="font-semibold">{department.people.length}</span>
                      <Icon name={open === key ? "chevronDown" : "chevronRight"} />
                    </button>
                    {open === key ? (
                      <ul className="flex flex-col gap-1 px-3 pb-2 text-sm">
                        {department.people.length === 0 ? (
                          <li className="text-muted-foreground">{t("nobodyHere")}</li>
                        ) : (
                          department.people.map((one) => (
                            <li key={one.id} className="flex items-center gap-2">
                              <Avatar
                                name={one.name}
                                userId={one.id}
                                className="size-5 text-[9px]"
                              />
                              {one.name}
                            </li>
                          ))
                        )}
                      </ul>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          </section>

          <section
            aria-labelledby="map-overlaps"
            className="flex flex-col gap-2 border-t border-border pt-4"
          >
            <h2 id="map-overlaps" className="text-sm font-semibold">
              {t("overlaps")}
            </h2>
            {map.intersections.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t("noOverlaps")}</p>
            ) : (
              <ul className="flex flex-col">
                {map.intersections.map((intersection) => {
                  const key = `i:${intersection.key}`;
                  return (
                    <li key={intersection.key} className="border-b border-border last:border-0">
                      <button
                        type="button"
                        aria-expanded={open === key}
                        onClick={() => setOpen(open === key ? null : key)}
                        className="flex w-full items-center gap-3 rounded-lg px-1 py-2 text-left hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                      >
                        <Dot departments={intersection.departments} />
                        <span className="flex min-w-0 flex-1 flex-col">
                          <span className="truncate text-sm font-medium">
                            {names(intersection)}
                          </span>
                          <span className="text-xs text-muted-foreground">
                            {t("people", { count: intersection.people.length })}
                          </span>
                        </span>
                      </button>
                      {open === key ? (
                        <div className="flex flex-col gap-1 px-1 pb-2 text-sm">
                          <span className="text-xs text-muted-foreground">
                            {t("sharedZones", { names: intersection.zones.join(", ") })}
                          </span>
                          {intersection.people.map((one) => (
                            <span key={one.id} className="flex items-center gap-2">
                              <Avatar
                                name={one.name}
                                userId={one.id}
                                className="size-5 text-[9px]"
                              />
                              {one.name}
                            </span>
                          ))}
                        </div>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            )}
            <p className="text-xs text-muted-foreground">{t("overlapHint")}</p>
          </section>
        </aside>
      </div>
    </div>
  );
}
