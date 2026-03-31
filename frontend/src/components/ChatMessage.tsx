import { Volume2 } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { ChatMessage as ChatMsg } from '@/api/client'

interface Props {
  message: ChatMsg
  onTTS: (text: string) => void
}

export default function ChatMessage({ message, onTTS }: Props) {
  const isUser = message.role === 'user'

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`
          max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed
          ${isUser
            ? 'bg-jamaica-green/10 text-jamaica-black rounded-br-md'
            : 'bg-cream-50 text-jamaica-black rounded-bl-md border border-cream-200'
          }
        `}
      >
        {!isUser && (
          <div className="flex items-center gap-2 mb-1.5">
            <span className="text-xs font-semibold text-jamaica-green">UsAIn Bot</span>
          </div>
        )}

        {isUser ? (
          <div className="whitespace-pre-wrap">{message.content}</div>
        ) : (
          <div className="prose prose-sm prose-gray max-w-none
            prose-headings:text-jamaica-black prose-headings:font-semibold
            prose-h2:text-base prose-h3:text-sm
            prose-strong:text-jamaica-black
            prose-li:my-0.5
            prose-p:my-1
            prose-ul:my-1
            prose-ol:my-1
            prose-table:text-xs prose-table:w-full prose-table:border-collapse
            prose-th:bg-cream-100 prose-th:text-jamaica-black prose-th:font-semibold prose-th:px-3 prose-th:py-1.5 prose-th:text-left prose-th:border prose-th:border-cream-200
            prose-td:px-3 prose-td:py-1.5 prose-td:border prose-td:border-cream-200 prose-td:text-gray-700
          ">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
          </div>
        )}

        {!isUser && (
          <button
            onClick={() => onTTS(message.content)}
            className="mt-2 flex items-center gap-1 text-xs text-gray-500 hover:text-jamaica-green transition-colors"
            title="Écouter"
          >
            <Volume2 className="w-3.5 h-3.5" />
            Écouter
          </button>
        )}

        <span className="block text-[10px] text-gray-500 mt-1.5 text-right">
          {new Date(message.created_at).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}
        </span>
      </div>
    </div>
  )
}
