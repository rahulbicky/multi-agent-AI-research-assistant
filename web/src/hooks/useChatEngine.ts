import * as React from "react";
import { chatApi, conversationsApi } from "@/lib/api";
import type { AgentActivityStep, AgentMode, AgentName, ChatMessage, SourceBundle } from "@/lib/types";
import { uid } from "@/lib/utils";

export interface ActiveTool {
  tool: string;
  label: string;
  status: "running" | "done" | "error";
  detail?: string;
}

export function useChatEngine(threadId: string | null, onThread: (id: string) => void) {
  const [messages, setMessages] = React.useState<ChatMessage[]>([]);
  const [streaming, setStreaming] = React.useState(false);
  const [agent, setAgent] = React.useState<string | null>(null);
  const [tools, setTools] = React.useState<ActiveTool[]>([]);
  const [activitySteps, setActivitySteps] = React.useState<AgentActivityStep[]>([]);
  const [loading, setLoading] = React.useState(false);
  const abortRef = React.useRef<AbortController | null>(null);
  const skipLoad = React.useRef(false);

  const markCreated = React.useCallback(() => {
    skipLoad.current = true;
  }, []);

  const stop = React.useCallback(() => {
    abortRef.current?.abort();
    if (threadId) void chatApi.stop(threadId);
    setStreaming(false);
  }, [threadId]);

  const load = React.useCallback(
    async (id: string) => {
      setLoading(true);
      setTools([]);
      setAgent(null);
      try {
        const res = await conversationsApi.messages(id);
        setMessages(res.messages);
        setAgent(res.agent_name || null);
      } catch {
        setMessages([]);
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  React.useEffect(() => {
    if (threadId) {
      if (skipLoad.current) {
        skipLoad.current = false;
        return;
      }
      void load(threadId);
    } else {
      setMessages([]);
    }
    return () => {
      // Do not abort an in-flight stream when transitioning null -> newly created threadId
      if (!skipLoad.current) {
        abortRef.current?.abort();
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [threadId]);

  const runStream = React.useCallback(
    async (makeIter: (signal: AbortSignal) => AsyncGenerator<any>) => {
      setStreaming(true);
      setTools([]);
      setActivitySteps([]);
      const controller = new AbortController();
      abortRef.current = controller;
      const iter = makeIter(controller.signal);
      let assistantId = uid("a");
      setMessages((prev) => {
        // ensure an assistant placeholder exists at the end
        if (prev.length && prev[prev.length - 1].role === "assistant" && !prev[prev.length - 1].content) {
          assistantId = prev[prev.length - 1].id;
          return prev;
        }
        return [...prev, { id: assistantId, role: "assistant", content: "", agent_name: null, created_at: new Date().toISOString() }];
      });

      try {
        for await (const ev of iter) {
          if (controller.signal.aborted) break;
          switch (ev.type) {
            case "status":
              setActivitySteps((prev) => [...prev.slice(-4), { phase: ev.phase, agent: ev.agent, label: ev.label }]);
              break;
            case "agent":
              setAgent(ev.agent);
              setMessages((prev) => prev.map((m) => (m.id === assistantId ? { ...m, agent_name: ev.agent as AgentName } : m)));
              break;
            case "tool":
              setTools((prev) => {
                const existing = prev.find((t) => t.tool === ev.tool && t.status === "running");
                if (existing) {
                  return prev.map((t) =>
                    t === existing ? { ...t, status: ev.status as any, detail: ev.detail ?? t.detail } : t,
                  );
                }
                return [...prev, { tool: ev.tool, label: ev.label || ev.tool, status: ev.status as any, detail: ev.detail }];
              });
              break;
            case "token":
              setMessages((prev) =>
                prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + ev.content } : m)),
              );
              break;
            case "sources": {
              const bundle: SourceBundle = { web: ev.web || [], documents: ev.documents || {} };
              setMessages((prev) => prev.map((m) => (m.id === assistantId ? { ...m, sources: bundle } : m)));
              break;
            }
            case "done":
              setAgent(ev.agent);
              break;
            case "error":
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId ? { ...m, content: m.content + `\n\n⚠️ ${ev.message}`, error: true } : m,
                ),
              );
              break;
          }
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, error: true } : m)),
          );
        }
      } finally {
        if (!controller.signal.aborted) setStreaming(false);
        abortRef.current = null;
      }
    },
    [],
  );

  const send = React.useCallback(
    async (text: string, mode: AgentMode = "auto") => {
      const id = threadId || uid("t");
      if (!threadId) {
        markCreated();
        onThread(id);
      }
      setMessages((prev) => [...prev, { id: uid("u"), role: "user", content: text, created_at: new Date().toISOString() }]);
      await runStream((signal) => chatApi.stream(id, text, mode, signal));
    },
    [threadId, onThread, runStream, markCreated],
  );

  const regenerate = React.useCallback(async (mode: AgentMode = "auto") => {
    if (!threadId) return;
    // drop trailing assistant message; backend rewinds the last human turn
    setMessages((prev) => {
      const copy = [...prev];
      if (copy.length && copy[copy.length - 1].role === "assistant") copy.pop();
      return copy;
    });
    await runStream((signal) => chatApi.regenerate(threadId, mode, signal));
  }, [threadId, runStream]);

  const edit = React.useCallback(
    async (userMessageIndex: number, text: string, mode: AgentMode = "auto") => {
      if (!threadId) return;
      await runStream((signal) => chatApi.edit(threadId, userMessageIndex, text, mode, signal));
    },
    [threadId, runStream],
  );

  /** Return the current thread id, creating (and navigating to) a new one if needed. */
  const ensureThread = React.useCallback(async (): Promise<string> => {
    if (threadId) return threadId;
    const id = uid("t");
    markCreated();
    onThread(id);
    return id;
  }, [threadId, onThread, markCreated]);

  return { messages, setMessages, streaming, agent, tools, activitySteps, loading, threadId, send, regenerate, edit, stop, markCreated, ensureThread };
}