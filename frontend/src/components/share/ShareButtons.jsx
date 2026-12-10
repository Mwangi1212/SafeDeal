import { useToast } from '../../context/ToastContext.jsx'
import '../transactions/transactions.css'

/**
 * One-tap sharing of a link with a ready-written message: WhatsApp,
 * Telegram, SMS, email, copying the message, and on phones the system share
 * sheet (which also reaches Instagram, Facebook and other installed apps).
 */
export default function ShareButtons({ text, url, title, label = 'Share', linkOnly = false }) {
  const toast = useToast()
  const canNativeShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function'
  const t = encodeURIComponent(text)
  const channels = [
    { key: 'whatsapp', label: 'WhatsApp', icon: 'whatsapp', href: `https://wa.me/?text=${t}`, className: 'is-whatsapp' },
    { key: 'telegram', label: 'Telegram', icon: 'telegram', href: linkOnly ? `https://t.me/share/url?url=${encodeURIComponent(url)}` : `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(text.replace(url, '').trim())}` },
    { key: 'sms', label: 'SMS', icon: 'chat-dots', href: `sms:?&body=${t}` },
    { key: 'email', label: 'Email', icon: 'envelope', href: `mailto:?subject=${encodeURIComponent(title)}&body=${t}` },
  ]

  const copyMessage = async () => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success('Message copied. Paste it into any chat, post or email.')
    } catch {
      toast.error('Could not copy. Select the text and copy it by hand.')
    }
  }

  const nativeShare = async () => {
    try {
      await navigator.share(linkOnly ? { url } : { title, text, url })
    } catch {
      /* the person closed the share sheet */
    }
  }

  return (
    <div className="sd-share__channels" role="group" aria-label={label}>
      {canNativeShare && (
        <button type="button" className="sd-share__btn" onClick={nativeShare}>
          <i className="bi bi-share" aria-hidden="true" /> Share…
        </button>
      )}
      {channels.map((c) => (
        <a key={c.key} className={`sd-share__btn ${c.className ?? ''}`} href={c.href} target="_blank" rel="noopener noreferrer">
          <i className={`bi bi-${c.icon}`} aria-hidden="true" /> {c.label}
        </a>
      ))}
      {!linkOnly && (
        <button type="button" className="sd-share__btn" onClick={copyMessage}>
          <i className="bi bi-chat-square-text" aria-hidden="true" /> Copy message
        </button>
      )}
    </div>
  )
}
