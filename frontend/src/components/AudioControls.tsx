import { useState, useRef, useCallback } from 'react'
import { Mic, MicOff, Loader2 } from 'lucide-react'
import { audioApi } from '@/api/client'

interface Props {
  onResult: (text: string) => void
}

export default function AudioControls({ onResult }: Props) {
  const [isRecording, setIsRecording] = useState(false)
  const [isProcessing, setIsProcessing] = useState(false)
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])

  const startRecording = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' })
      mediaRecorderRef.current = mediaRecorder
      chunksRef.current = []

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) {
          chunksRef.current.push(e.data)
        }
      }

      mediaRecorder.onstop = async () => {
        // Stop all tracks
        stream.getTracks().forEach(track => track.stop())

        const audioBlob = new Blob(chunksRef.current, { type: 'audio/webm' })
        setIsProcessing(true)

        try {
          const text = await audioApi.stt(audioBlob)
          if (text.trim()) {
            onResult(text.trim())
          }
        } catch (err) {
          console.error('STT error:', err)
        } finally {
          setIsProcessing(false)
        }
      }

      mediaRecorder.start()
      setIsRecording(true)
    } catch (err) {
      console.error('Microphone access denied:', err)
    }
  }, [onResult])

  const stopRecording = useCallback(() => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop()
      setIsRecording(false)
    }
  }, [isRecording])

  if (isProcessing) {
    return (
      <div className="w-12 h-12 rounded-2xl bg-jamaica-green-light flex items-center justify-center">
        <Loader2 className="w-5 h-5 text-jamaica-green animate-spin" />
      </div>
    )
  }

  return (
    <button
      onMouseDown={startRecording}
      onMouseUp={stopRecording}
      onMouseLeave={stopRecording}
      onTouchStart={startRecording}
      onTouchEnd={stopRecording}
      className={`
        w-12 h-12 rounded-2xl flex items-center justify-center transition-all
        ${isRecording
          ? 'bg-red-500 text-white scale-110 shadow-lg shadow-red-500/30 animate-pulse'
          : 'bg-cream-100 text-gray-500 hover:bg-cream-200 hover:text-jamaica-black border border-cream-200'
        }
      `}
      title={isRecording ? 'Relâchez pour envoyer' : 'Maintenez pour parler'}
    >
      {isRecording ? (
        <MicOff className="w-5 h-5" />
      ) : (
        <Mic className="w-5 h-5" />
      )}
    </button>
  )
}
