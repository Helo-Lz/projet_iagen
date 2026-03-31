import { useState, useEffect, useRef } from 'react'
import { Send, Volume2, Trash2 } from 'lucide-react'
import { createChatSocket, chatApi, audioApi, type ChatMessage as ChatMsg } from '@/api/client'
import ChatMessage from '@/components/ChatMessage'
import AudioControls from '@/components/AudioControls'
import ConfirmDialog from '@/components/ConfirmDialog'

export default function Chat() {
  const [messages, setMessages] = useState<ChatMsg[]>([])
  const [input, setInput] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const [stepMessage, setStepMessage] = useState<string | null>(null)
  const [isConnected, setIsConnected] = useState(false)
  const [showClearConfirm, setShowClearConfirm] = useState(false)
  const socketRef = useRef<WebSocket | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const userId = 1 // Default user

  useEffect(() => {
    // Load chat history
    chatApi.getHistory(userId).then(res => {
      setMessages(res.data)
    }).catch(() => {})

    // Connect WebSocket
    connectSocket()

    return () => {
      socketRef.current?.close()
    }
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isTyping])

  const connectSocket = () => {
    const socket = createChatSocket(userId)
    
    socket.onopen = () => {
      setIsConnected(true)
    }

    socket.onmessage = (event) => {
      const data = JSON.parse(event.data)
      if (data.type === 'typing') {
        setIsTyping(true)
        setStepMessage(null)
      } else if (data.type === 'step') {
        // Intermediate progress from long-running handlers
        setIsTyping(true)
        setStepMessage(data.content)
      } else if (data.type === 'message') {
        setIsTyping(false)
        setStepMessage(null)
        setMessages(prev => [...prev, {
          role: data.role,
          content: data.content,
          created_at: new Date().toISOString(),
        }])
      } else if (data.type === 'error') {
        setIsTyping(false)
        setStepMessage(null)
      }
    }

    socket.onclose = () => {
      setIsConnected(false)
      // Reconnect after 3 seconds
      setTimeout(connectSocket, 3000)
    }

    socketRef.current = socket
  }

  const sendMessage = () => {
    if (!input.trim() || !socketRef.current) return

    const userMessage: ChatMsg = {
      role: 'user',
      content: input.trim(),
      created_at: new Date().toISOString(),
    }

    setMessages(prev => [...prev, userMessage])
    socketRef.current.send(JSON.stringify({ message: input.trim() }))
    setInput('')
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  const handleSTTResult = (text: string) => {
    setInput(text)
  }

  const handleTTS = async (text: string) => {
    try {
      const audioBlob = await audioApi.tts(text)
      const audioUrl = URL.createObjectURL(audioBlob)
      const audio = new Audio(audioUrl)
      audio.play()
    } catch (err) {
      console.error('TTS error:', err)
    }
  }

  const handleClearChat = async () => {
    try {
      await chatApi.deleteHistory(userId)
      setMessages([])
    } catch (err) {
      console.error('Clear chat error:', err)
    } finally {
      setShowClearConfirm(false)
    }
  }

  return (
    <div className="flex flex-col h-[calc(100vh-5rem)]">
      {/* Fixed header bar — always visible */}
      <div className="flex items-center justify-between text-xs text-gray-500 bg-white border border-cream-200 rounded-t-2xl px-4 py-2">
        <span className="flex items-center gap-1.5">
          <span className={`w-2 h-2 rounded-full ${isConnected ? 'bg-jamaica-green' : 'bg-red-400'}`} />
          {isConnected ? 'Connecté' : 'Déconnecté'}
        </span>
        {messages.length > 0 && (
          <button
            onClick={() => setShowClearConfirm(true)}
            className="flex items-center gap-1 text-gray-500 hover:text-red-500 transition-colors"
            title="Effacer la conversation"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Effacer
          </button>
        )}
      </div>

      {/* Scrollable messages area */}
      <div className="flex-1 overflow-y-auto bg-white border-x border-b border-cream-200 rounded-b-2xl shadow-sm p-4 space-y-4">
        {messages.length === 0 && (
          <div className="text-center py-12">
            <div className="w-16 h-16 bg-jamaica-green/10 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <Volume2 className="w-8 h-8 text-jamaica-green" />
            </div>
            <h3 className="font-semibold text-jamaica-black mb-2">Bienvenue !</h3>
            <p className="text-gray-500 text-sm max-w-md mx-auto">
              Je suis votre coach de course à pied IA. Dites-moi votre niveau et vos objectifs, 
              et je créerai un programme personnalisé pour vous !
            </p>
            <div className="flex flex-wrap justify-center gap-2 mt-6">
              {['Créer un programme 10km', 'Je débute la course', 'Préparer un semi-marathon'].map(suggestion => (
                <button
                  key={suggestion}
                  onClick={() => { setInput(suggestion); }}
                  className="text-sm px-4 py-2 rounded-xl border border-cream-200 text-gray-500 hover:border-jamaica-green hover:text-jamaica-black transition-colors"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, idx) => (
          <ChatMessage key={idx} message={msg} onTTS={handleTTS} />
        ))}

        {isTyping && (
          <div className="flex items-start gap-3 text-sm">
            <div className="flex flex-col gap-1.5 bg-cream-50 border border-cream-200 rounded-2xl rounded-bl-md px-4 py-3 max-w-[80%]">
              <div className="flex items-center gap-2">
                <div className="flex gap-1">
                  <span className="w-2 h-2 bg-jamaica-green rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                  <span className="w-2 h-2 bg-jamaica-green rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                  <span className="w-2 h-2 bg-jamaica-green rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                </div>
                <span className="text-gray-500">
                  {stepMessage || 'UsAIn Bot réfléchit...'}
                </span>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input area */}
      <div className="mt-4 flex items-end gap-3">
        <AudioControls onResult={handleSTTResult} />
        
        <div className="flex-1 relative">
          <textarea
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Écrivez votre message..."
            rows={1}
            className="w-full resize-none rounded-2xl border border-cream-200 bg-white px-4 py-3 pr-12 text-sm focus:outline-none focus:border-jamaica-green focus:ring-1 focus:ring-jamaica-green/30 placeholder:text-gray-500"
          />
          <button
            onClick={sendMessage}
            disabled={!input.trim()}
            className="absolute right-2 bottom-2 p-2 rounded-xl bg-jamaica-green hover:bg-jamaica-green-dark disabled:bg-cream-200 disabled:cursor-not-allowed transition-colors"
          >
            <Send className="w-4 h-4 text-white" />
          </button>
        </div>
      </div>

      {/* Confirm dialog for clearing chat */}
      <ConfirmDialog
        open={showClearConfirm}
        title="Effacer la conversation"
        message="Toute la conversation sera supprimée. Cette action est irréversible."
        confirmLabel="Effacer"
        cancelLabel="Annuler"
        onConfirm={handleClearChat}
        onCancel={() => setShowClearConfirm(false)}
      />
    </div>
  )
}
