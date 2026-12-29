import { useEffect, useRef, useState, lazy, Suspense } from "react";
import { Maximize2, X } from "lucide-react";
import SpecularButton from "./SpecularButton";
import "./drift.css";
const Plot = lazy(() => import("./Plot"));
const exams = ["CIA 1", "CIA 2", "SEM"];
const percent = (v) => (v == null ? "No results" : v.toFixed(1) + "%");
function Details({ kind, data }) {
  if (kind === "subjects")
    return (
      <>
        <h3>Subject averages</h3>
        {data.length === 0 && <p>No subject scores available.</p>}
        {data.map((r, i) => (
          <div className="subjectDetail" key={i}>
            <b>{r.name}</b>
            <div>
              {exams.map((x, j) => (
                <span key={x}>
                  <small>{x}</small>
                  {percent(r.values[j])}
                </span>
              ))}
            </div>
          </div>
        ))}
      </>
    );
  if (kind === "line" || kind === "bar") {
    const graded = data
      .map((v, i) => ({ v, name: exams[i] }))
      .filter((x) => x.v != null);
    const change = graded.length > 1 ? graded.at(-1)!.v - graded[0].v : null;
    return (
      <>
        <h3>Class averages</h3>
        {exams.map((x, i) => (
          <div className="driftRow" key={x}>
            {x}
            <b>{percent(data[i])}</b>
          </div>
        ))}
        {change != null && (
          <p>
            From {graded[0].name} to {graded.at(-1)!.name}, the average{" "}
            {change === 0
              ? "stayed the same"
              : (change > 0 ? "rose" : "fell") +
                " by " +
                Math.abs(change).toFixed(1) +
                " percentage points"}
            .
          </p>
        )}
        <small>
          Subject marks are converted to percentages. Missing results and
          absences are excluded.
        </small>
      </>
    );
  }
  const pass = kind === "outcomes",
    labels = pass
      ? ["Pass", "Fail"]
      : ["90–100%", "80–89%", "70–79%", "60–69%", "Below 60%"];
  const total = data.reduce((sum, n) => sum + n, 0);
  return (
    <>
      <h3>{total} students assessed</h3>
      {labels.map((label, i) => (
        <div className="driftRow" key={label}>
          {label}
          <b>
            {data[i]} {total > 0 && " · " + percent((100 * data[i]) / total)}
          </b>
        </div>
      ))}
      <p>
        {pass
          ? "Pass and fail counts use the passing threshold configured for each class."
          : "Ranges use weighted overall scores from comparable completed exams."}
      </p>
    </>
  );
}
// Adapted from React Bits DriftWall. Keep live charts stationary and lift the active tile into the top layer.
export default function DriftWall({ title, kind, data, scope, children }) {
  const [expanded, set] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const tile = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!expanded) return;
    const el = dialog.current!;
    const from = tile.current!.getBoundingClientRect();
    el.showModal();
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const dx = from.x + from.width / 2 - innerWidth / 2,
        dy = from.y + from.height / 2 - innerHeight / 2;
      el.firstElementChild!.animate(
        [
          {
            transform:
              "perspective(1200px) translate3d(" +
              dx +
              "px," +
              dy +
              "px,-64px) scale(" +
              Math.min(
                from.width / el.offsetWidth,
                from.height / el.offsetHeight,
              ) +
              ")",
            opacity: 0.55,
          },
          {
            transform: "perspective(1200px) translateZ(0) scale(1)",
            opacity: 1,
          },
        ],
        { duration: 420, easing: "cubic-bezier(0.22,1,0.36,1)" },
      );
    }
    return () => el.close();
  }, [expanded]);
  function close() {
    set(false);
  }
  return (
    <>
      <div className="driftTile" ref={tile} onClick={() => set(true)}>
        {children}
        <SpecularButton
          className="expandChart"
          aria-label={"Expand " + title}
          aria-haspopup="dialog"
        >
          <Maximize2 />
        </SpecularButton>
      </div>
      {expanded && (
        <dialog
          ref={dialog}
          className="chartDialog"
          aria-label={title}
          onCancel={close}
          onClick={(e) => {
            e.stopPropagation();
            if (e.target === e.currentTarget) close();
          }}
        >
          <div className="chartSheet">
            <div className="driftHead">
              <div>
                <small>{scope}</small>
                <h2>{title}</h2>
              </div>
              <SpecularButton aria-label="Close chart" onClick={close}>
                <X />
              </SpecularButton>
            </div>
            <div className="driftBody">
              <div className="largePlot">
                <Suspense fallback="Loading chart…">
                  <Plot kind={kind} data={data} expanded />
                </Suspense>
              </div>
              <div className="driftDetails">
                <Details kind={kind} data={data} />
              </div>
            </div>
          </div>
        </dialog>
      )}
    </>
  );
}
