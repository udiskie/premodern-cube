"use client";
import { useCallback, useEffect, useState } from "react";

export type Bookmark = { slug: string; name: string; image: string; at: number };

const STORE = "bookmarks";

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open("premodern", 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: "slug" });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function run<T>(mode: IDBTransactionMode, work: (s: IDBObjectStore) => { readonly result: T }): Promise<T> {
  const db = await open();
  try {
    return await new Promise<T>((resolve, reject) => {
      const tx = db.transaction(STORE, mode);
      const req = work(tx.objectStore(STORE));
      tx.oncomplete = () => resolve(req.result);
      tx.onerror = tx.onabort = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
}

/** Marked cards, kept in IndexedDB. One mark per card, so every reprint of it shows as marked. */
export function useBookmarks() {
  const [marks, setMarks] = useState<Map<string, Bookmark>>(new Map());
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try {
      const all = await run<Bookmark[]>("readonly", (s) => s.getAll());
      setMarks(new Map(all.sort((a, b) => a.at - b.at).map((b) => [b.slug, b])));
    } catch {
      setError("This browser isn't allowing saved marks (private window?).");
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const change = async (work: (s: IDBObjectStore) => { readonly result: unknown }) => {
    try {
      await run("readwrite", work);
      setError("");
    } catch {
      setError("The mark couldn't be saved in this browser.");
    }
    await load();
  };
  return {
    marks, error,
    toggle: (c: Omit<Bookmark, "at">) => change((s) => (marks.has(c.slug) ? s.delete(c.slug) : s.put({ ...c, at: Date.now() }))),
    clear: () => change((s) => s.clear()),
  };
}
