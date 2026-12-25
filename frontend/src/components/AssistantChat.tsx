import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, MessageCircle, Send, X } from 'lucide-react';

type ChatMessage = {
  id: number;
  from: 'assistant' | 'user';
  text: string;
  link?: { to: string; label: string };
};

const welcomeMessage: ChatMessage = {
  id: 1,
  from: 'assistant',
  text: 'Hi! I can help you find features and explain how to use PoultryPro.',
};

function getReply(question: string): Omit<ChatMessage, 'id' | 'from'> {
  const text = question.toLowerCase();
  if (/flock|bird|livestock/.test(text)) {
    return {
      text: 'Manage flock registrations, individual birds, laying status, and population movements here.',
      link: { to: '/livestock', label: 'Open Birds & Flocks' },
    };
  }
  if (/egg/.test(text)) {
    return {
      text: 'Egg collection, inventory, and stock movements are available on the Eggs page.',
      link: { to: '/eggs', label: 'Open Eggs & Inventory' },
    };
  }
  if (/feed/.test(text)) {
    return {
      text: 'Feed products, stock purchases, consumption, and balances are tracked on the Feed page.',
      link: { to: '/feed', label: 'Open Feed Management' },
    };
  }
  if (/health|sick|vaccine|mortality|death/.test(text)) {
    return {
      text: 'Record health events, vaccination schedules, and mortality from the Health page.',
      link: { to: '/health', label: 'Open Health & Mortality' },
    };
  }
  if (/shed/.test(text)) {
    return {
      text: 'Create and manage farm sheds and their capacity from the Sheds page.',
      link: { to: '/sheds', label: 'Open Sheds' },
    };
  }
  if (/export|download|report/.test(text)) {
    return {
      text: 'Reports can be filtered by date and downloaded as CSV, Excel, or PDF. The livestock page also exports the selected tab as CSV.',
      link: { to: '/reports', label: 'Open Reports & Exports' },
    };
  }
  if (/sale|customer|finance|expense|payment/.test(text)) {
    return {
      text: 'Sales and customers are managed on Sales. Financial summaries are available to admins and managers.',
      link: { to: '/sales', label: 'Open Sales & Customers' },
    };
  }
  return {
    text: 'Try asking about flocks, eggs, feed, health, sheds, reports, sales, or how to export data.',
  };
}

export const AssistantChat: React.FC = () => {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([welcomeMessage]);
  const nextId = useRef(2);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, open]);

  const sendMessage = (value: string) => {
    const text = value.trim();
    if (!text) return;
    const userMessage: ChatMessage = { id: nextId.current++, from: 'user', text };
    const reply = getReply(text);
    setMessages((current) => [
      ...current,
      userMessage,
      { ...reply, id: nextId.current++, from: 'assistant' },
    ]);
    setInput('');
  };

  return (
    <div className="fixed bottom-4 right-4 z-40">
      {open && (
        <section
          aria-label="PoultryPro chat assistant"
          className="mb-3 flex h-[min(30rem,calc(100vh-7rem))] w-[calc(100vw-2rem)] max-w-sm flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl"
        >
          <header className="flex items-center justify-between bg-brand-900 px-4 py-3 text-white">
            <div className="flex items-center gap-2">
              <span className="rounded-lg bg-white/10 p-2"><Bot className="h-4 w-4" /></span>
              <div>
                <h2 className="text-sm font-semibold">Farm Helper</h2>
                <p className="text-[11px] text-emerald-100">PoultryPro guide</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="rounded-lg p-1.5 text-emerald-100 hover:bg-white/10 hover:text-white"
              aria-label="Close chat"
            >
              <X className="h-4 w-4" />
            </button>
          </header>

          <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50 p-4" role="log" aria-live="polite">
            {messages.map((message) => (
              <div key={message.id} className={message.from === 'user' ? 'flex justify-end' : 'flex justify-start'}>
                <div
                  className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm ${
                    message.from === 'user'
                      ? 'rounded-br-sm bg-brand-700 text-white'
                      : 'rounded-bl-sm border border-slate-200 bg-white text-slate-700'
                  }`}
                >
                  <p>{message.text}</p>
                  {message.link && (
                    <Link
                      to={message.link.to}
                      onClick={() => setOpen(false)}
                      className="mt-2 inline-flex text-xs font-semibold text-brand-700 underline underline-offset-2"
                    >
                      {message.link.label}
                    </Link>
                  )}
                </div>
              </div>
            ))}
            <div ref={endRef} />
          </div>

          <form
            className="flex items-center gap-2 border-t border-slate-200 bg-white p-3"
            onSubmit={(event) => {
              event.preventDefault();
              sendMessage(input);
            }}
          >
            <input
              aria-label="Ask the farm helper"
              className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-brand-600 focus:ring-2 focus:ring-brand-600/20"
              placeholder="Ask about the farm app..."
              value={input}
              onChange={(event) => setInput(event.target.value)}
            />
            <button
              type="submit"
              disabled={!input.trim()}
              className="rounded-lg bg-brand-700 p-2 text-white hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-50"
              aria-label="Send message"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        aria-label={open ? 'Close farm helper' : 'Open farm helper'}
        className="ml-auto flex items-center gap-2 rounded-full bg-brand-700 px-4 py-3 text-sm font-semibold text-white shadow-lg transition hover:bg-brand-800"
      >
        {open ? <X className="h-5 w-5" /> : <MessageCircle className="h-5 w-5" />}
        <span>{open ? 'Close' : 'Farm Helper'}</span>
      </button>
    </div>
  );
};
