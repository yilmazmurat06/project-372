import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "../api";
import { Card, Empty, ErrorBox, Loading, Page } from "../components/ui";
import { fmtDateTime } from "../format";
import { errorText, useFetch } from "../hooks";
import { splitPolicyText } from "../policyText";
import { useToast } from "../toast";
import type { ChatMessage, ChatSession, PolicyChunk } from "../types";

function PolicyText({ chunks, cited }: { chunks: PolicyChunk[]; cited: number | null }) {
  const text = splitPolicyText(chunks, cited);
  return <p>{text.before}{text.cited && <mark>{text.cited}</mark>}{text.after}</p>;
}

export default function Assistant() {
  const sessions = useFetch(() => api.get<ChatSession[]>("/chat/sessions"));
  const [active, setActive] = useState<number | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [policy, setPolicy] = useState<PolicyChunk[] | null>(null);
  const [cited, setCited] = useState<number | null>(null);
  const policyRef = useRef<HTMLDivElement>(null);
  const toast = useToast();
  // Kaynak metni sohbet panelinin altında açılır; görünür olsun diye oraya kaydırılır ve alıntılanan parça vurgulanır.
  useEffect(() => {
    if (policy) policyRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [policy]);
  const [asking, setAsking] = useState<string | null>(null); // yanıt beklenirken gösterilen soru

  useEffect(() => {
    if (active === null && sessions.data?.length) setActive(sessions.data[0].session_id);
  }, [active, sessions.data]);

  const history = useFetch(
    () => active === null ? Promise.resolve([] as ChatMessage[]) : api.get<ChatMessage[]>(`/chat/sessions/${active}/messages`, { limit: 200 }),
    [active],
  );

  const newSession = async () => {
    setBusy(true);
    setProblem(null);
    try {
      const result = await api.post<{ session_id: number }>("/chat/sessions");
      setActive(result.session_id);
      setPolicy(null);
      sessions.reload();
    } catch (error) {
      setProblem(errorText(error));
    } finally {
      setBusy(false);
    }
  };

  const send = async (event: FormEvent) => {
    event.preventDefault();
    const content = message.trim();
    if (!content || busy) return;
    setBusy(true);
    setProblem(null);
    try {
      let sessionId = active;
      if (sessionId === null) {
        const result = await api.post<{ session_id: number }>("/chat/sessions");
        sessionId = result.session_id;
        setActive(sessionId);
      }
      setAsking(content);
      setMessage("");
      await api.post(`/chat/sessions/${sessionId}/messages`, { message: content });
      // İlk sohbette `active` bu çağrıda belirlendi; koşulsuz yenilenmezse soru ve yanıt görünmez.
      history.reload();
      sessions.reload();
    } catch (error) {
      setProblem(errorText(error));
      setMessage(content);
    } finally {
      setAsking(null);
      setBusy(false);
    }
  };

  const openSource = async (docId: number, chunkNo: number) => {
    setProblem(null);
    try {
      setPolicy(await api.get<PolicyChunk[]>(`/policies/${docId}`));
      setCited(chunkNo);
    } catch (error) {
      setProblem(errorText(error));
      toast.error("Kaynak açılamadı", errorText(error));
    }
  };

  return (
    <Page title="BEM Asistan" actions={<button disabled={busy} onClick={newSession}>Yeni sohbet</button>}>
      <p className="muted">Yemek menüsünü ve kaynaklı şirket mevzuatını sorabilirsin. Yanıtlar demo verilerine dayanır.</p>
      {problem && <ErrorBox message={problem} />}
      <div className="chat-layout">
        <Card className="chat-sessions" role="complementary" aria-label="Sohbetlerim">
          <h2>Sohbetlerim</h2>
          {sessions.error ? <ErrorBox message={sessions.error} retry={sessions.reload} /> : sessions.loading && !sessions.data ? <Loading /> : sessions.data?.length === 0 ? (
            <Empty>Henüz sohbet yok.</Empty>
          ) : (
            <div className="session-list">
              {sessions.data?.map((session) => (
                <button
                  className={active === session.session_id ? "session active" : "session"}
                  key={session.session_id}
                  onClick={() => { setActive(session.session_id); setPolicy(null); }}
                >
                  Sohbet #{session.session_id}
                  <small>{fmtDateTime(session.last_message_at ?? session.started_at)}</small>
                </button>
              ))}
            </div>
          )}
        </Card>

        <Card className="chat-panel">
          <div className="chat-messages" aria-live="polite">
            {history.error ? <ErrorBox message={history.error} retry={history.reload} /> : history.loading && !history.data?.length ? <Loading /> : history.data?.length === 0 ? (
              <Empty>İlk sorunu yazarak sohbeti başlat.</Empty>
            ) : history.data?.map((row) => (
              <article className={`message ${row.sender === "USER" ? "from-user" : "from-assistant"}`} key={row.message_id}>
                <small className="muted">{row.sender === "USER" ? "Sen" : "BEM Asistan"}</small>
                <p>{row.content}</p>
                {!!row.sources?.length && (
                  <div className="sources">
                    <small>Kaynaklar:</small>
                    {row.sources.map((source) => (
                      <button className="link" key={`${source.doc_id}-${source.chunk_no}`} onClick={() => openSource(source.doc_id, source.chunk_no)}>
                        {source.title ? `${source.title} v${source.version}` : `Doküman #${source.doc_id}`} · Parça {source.chunk_no}
                      </button>
                    ))}
                  </div>
                )}
              </article>
            ))}
            {asking && (
              <>
                <article className="message from-user"><small className="muted">Sen</small><p>{asking}</p></article>
                <p className="muted">BEM Asistan yanıtlıyor… Mevzuat soruları birkaç dakika sürebilir.</p>
              </>
            )}
          </div>

          <div className="row quick-questions">
            <button disabled={busy} onClick={() => setMessage("Bugünkü menüde ne var?")}>Bugünkü menü</button>
            <button disabled={busy} onClick={() => setMessage("Yurt dışı günlük yemek limiti nedir?")}>Yemek limiti</button>
            <button disabled={busy} onClick={() => setMessage("Kendi izin talebimi onaylayabilir miyim?")}>İzin onayı</button>
          </div>
          <form className="chat-compose" onSubmit={send}>
            <textarea
              aria-label="BEM Asistan'a soru"
              rows={3}
              maxLength={4000}
              placeholder="Bir soru yaz…"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
            />
            <button className="primary" disabled={busy || !message.trim()}>{busy ? "Gönderiliyor…" : "Gönder"}</button>
          </form>
        </Card>
      </div>

      <div ref={policyRef} className="scroll-anchor" />
      {policy && (
        <Card className="policy-source">
          <div className="row spread">
            <h2>{policy[0]?.title} · v{policy[0]?.version}</h2>
            <button className="link" onClick={() => setPolicy(null)}>Kapat</button>
          </div>
          <PolicyText chunks={policy} cited={cited} />
        </Card>
      )}
    </Page>
  );
}
