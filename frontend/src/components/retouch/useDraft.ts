import { useEffect, useRef, useState } from "react";
import { errorMessage, saveDraft, type Draft, type Edit } from "../../api/retouch";

/** One in-flight write per editor. A late acknowledgement can only advance its own revision. */
export function useDraft(imageId: number, initial: Draft, sourceHash: (source: string) => string | undefined) {
  const [edit, setEdit] = useState<Edit>(() => {
    const source = initial.source || "original";
    // Explicit prior versions are immutable. Only a Gallery or working source can drift.
    const expected_hash = source === "original" || source === "working" ? initial.expected_hash || sourceHash(source) : undefined;
    return { settings: initial.settings, source, expected_hash };
  });
  const stale = !!edit.expected_hash && edit.expected_hash !== sourceHash(edit.source);
  const [saved, setSaved] = useState(edit);
  const [writing, setWriting] = useState(false);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(initial.revision);
  const accepted = useRef({ edit, revision });
  const writingTask = useRef<Promise<boolean> | null>(null);
  const past = useRef<Edit[]>([]);
  const future = useRef<Edit[]>([]);
  const gesture = useRef({ key: "", time: 0 });
  const dirty = edit !== saved;

  function change(next: Edit, slider = "") {
    const now = Date.now();
    if (!slider || gesture.current.key !== slider || now - gesture.current.time > 500) {
      past.current = [...past.current.slice(-79), edit];
    }
    gesture.current = { key: slider, time: now };
    future.current = [];
    setEdit(next);
  }
  function step(from: Edit[], to: Edit[]) {
    const next = from.pop();
    if (!next) return;
    to.push(edit);
    gesture.current.key = "";
    setEdit(next);
  }

  async function flush(): Promise<boolean> {
    if (writingTask.current && !await writingTask.current) return false;
    if (accepted.current.edit === edit) return true;
    if (stale) return false;
    if (writingTask.current) return flush();
    setWriting(true);
    const task = saveDraft(imageId, { ...edit, revision: accepted.current.revision }).then((result) => {
      accepted.current = { edit, revision: result.revision };
      setSaved(edit);
      setRevision(result.revision);
      setError("");
      return true;
    }).catch((e) => {
      setError(errorMessage(e));
      return false;
    }).finally(() => {
      writingTask.current = null;
      setWriting(false);
    });
    writingTask.current = task;
    return task;
  }

  useEffect(() => {
    if (!dirty || writing || error || stale) return;
    const timer = window.setTimeout(flush, 550);
    return () => window.clearTimeout(timer);
  }, [edit, dirty, writing, error, stale]);

  useEffect(() => {
    if (!dirty && !writing) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = true;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty, writing]);

  return {
    edit, change, revision, error, writing, dirty, stale, flush,
    canUndo: !!past.current.length, canRedo: !!future.current.length,
    undo: () => step(past.current, future.current), redo: () => step(future.current, past.current),
  };
}
