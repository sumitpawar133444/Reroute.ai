import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { chat, type ChatResponse } from "./api";
import { MarkdownMessage } from "./ui/MarkdownMessage";

type Message = { role: "user" | "assistant"; content: string };

const SUGGESTED_PROMPTS = [
  "Dashboard summary",
  "Show open incidents",
  "What are my shipments?",
  "Show me my orders",
  "Show notifications",
  "Show order ORD-001",
];

export function ChatAssistant() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [failedQuestion, setFailedQuestion] = useState("");
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const anchor = messagesEndRef.current;
    if (typeof anchor?.scrollIntoView === "function") {
      anchor.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, loading]);

  const openChat = () => {
    setIsOpen(true);
    window.setTimeout(() => inputRef.current?.focus(), 100);
  };

  const closeChat = () => {
    setIsOpen(false);
    window.setTimeout(() => toggleRef.current?.focus(), 0);
  };

  const sendMessage = async (question: string) => {
    const message = question.trim();
    if (!message || loading) return;

    setInput("");
    setLoading(true);
    setError("");
    setFailedQuestion("");
    setMessages((current) => [...current, { role: "user", content: message }]);

    try {
      const response: ChatResponse = await chat(message);
      setMessages((current) => [...current, { role: "assistant", content: response.answer }]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to reach the assistant.");
      setFailedQuestion(message);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void sendMessage(input);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage(input);
    }
  };

  const copyAnswer = async (content: string, index: number) => {
    if (!navigator.clipboard?.writeText) return;
    try {
      await navigator.clipboard.writeText(content);
      setCopiedIndex(index);
      window.setTimeout(() => setCopiedIndex(null), 1600);
    } catch {
      setCopiedIndex(null);
    }
  };

  return (
    <>
      <button
        ref={toggleRef}
        className={`chat-toggle ${isOpen ? "open" : ""}`}
        type="button"
        onClick={() => (isOpen ? closeChat() : openChat())}
        aria-label={isOpen ? "Close Control Tower Assistant" : "Open Control Tower Assistant"}
        aria-expanded={isOpen}
      >
        <span className="chat-toggle-icon" aria-hidden="true">
          {isOpen ? (
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M18 6L6 18M6 6l12 12" />
            </svg>
          ) : (
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
            </svg>
          )}
        </span>
        <span className="chat-toggle-label">CT Assistant</span>
      </button>

      {isOpen && (
        <section className="chat-panel" aria-label="Control Tower Assistant">
          <header className="chat-header">
            <div className="chat-title">
              <span className="assistant-mark" aria-hidden="true">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                </svg>
              </span>
              <div>
                <strong>Control Tower Assistant</strong>
                <span>Operational intelligence, scoped to your organization</span>
              </div>
            </div>
            <button className="chat-close" type="button" onClick={closeChat} aria-label="Close assistant">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M18 6L6 18M6 6l12 12" />
              </svg>
            </button>
          </header>

          <div className="chat-messages" role="log" aria-live="polite">
            {messages.length === 0 && !loading && (
              <div className="chat-welcome">
                <span className="eyebrow">Read-only briefing</span>
                <h2>What would you like to review?</h2>
                <p>Ask about the live network, shipments, orders, incidents, or notifications.</p>
                <div className="chat-prompts">
                  {SUGGESTED_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void sendMessage(prompt)}
                      className="prompt-button"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((message, index) => (
              <article key={`${message.role}-${index}`} className={`chat-message ${message.role}`}>
                {message.role === "assistant" && (
                  <div className="message-meta">
                    <span>Control Tower brief</span>
                    <button
                      type="button"
                      onClick={() => void copyAnswer(message.content, index)}
                      className="copy-button"
                    >
                      {copiedIndex === index ? (
                        <>
                          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                            <polyline points="20 6 9 17 4 12" />
                          </svg>
                          Copied
                        </>
                      ) : (
                        <>
                          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                            <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                            <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                          </svg>
                          Copy
                        </>
                      )}
                    </button>
                  </div>
                )}
                <div className="message-content">
                  {message.role === "assistant" ? (
                    <MarkdownMessage content={message.content} />
                  ) : (
                    message.content
                  )}
                </div>
              </article>
            ))}
            {loading && (
              <article className="chat-message assistant loading" aria-label="Assistant is preparing a response">
                <div className="message-content">
                  <div className="typing-indicator">
                    <span /><span /><span />
                  </div>
                  <span className="typing-text">Reviewing network data…</span>
                </div>
              </article>
            )}
            {error && (
              <div className="chat-error" role="alert">
                <span>{error}</span>
                <button type="button" onClick={() => void sendMessage(failedQuestion)}>
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="1 4 1 10 7 10" />
                    <path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10" />
                  </svg>
                  Retry
                </button>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <form onSubmit={handleSubmit} className="chat-input-form">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about your supply chain…"
              disabled={loading}
              rows={1}
              aria-label="Chat input"
            />
            <button
              type="submit"
              disabled={!input.trim() || loading}
              aria-label="Send"
              className="chat-send-button"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="12" y1="19" x2="12" y2="5" />
                <polyline points="5 12 12 5 19 12" />
              </svg>
            </button>
          </form>
          <p className="chat-keyboard-hint">Enter to send · Shift + Enter for a new line</p>
        </section>
      )}
    </>
  );
}
