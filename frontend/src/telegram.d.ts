/** Типы Telegram WebApp SDK, которые использует приложение. */
interface TelegramWebAppUser {
  id: number
  first_name: string
  last_name?: string
  username?: string
  photo_url?: string
}

interface TelegramWebApp {
  version?: string
  isVersionAtLeast?(version: string): boolean
  initData: string
  initDataUnsafe?: { user?: TelegramWebAppUser }
  ready(): void
  expand(): void
  showScanQrPopup?: (
    params: { text?: string },
    callback: (text: string) => boolean,
  ) => void
  closeScanQrPopup?: () => void
  BackButton?: {
    show(): void
    hide(): void
    onClick(callback: () => void): void
    offClick(callback: () => void): void
  }
  MainButton?: {
    setText(text: string): void
    show(): void
    hide(): void
    enable(): void
    disable(): void
    onClick(callback: () => void): void
    offClick(callback: () => void): void
  }
  HapticFeedback?: {
    impactOccurred(style: 'light' | 'medium' | 'heavy' | 'rigid' | 'soft'): void
    notificationOccurred(type: 'error' | 'success' | 'warning'): void
    selectionChanged(): void
  }
  themeParams?: {
    bg_color?: string
    text_color?: string
    hint_color?: string
    button_color?: string
    button_text_color?: string
    link_color?: string
    secondary_bg_color?: string
  }
  viewportStableHeight?: number
  onEvent?(eventType: 'viewportChanged' | 'themeChanged', callback: () => void): void
  offEvent?(eventType: 'viewportChanged' | 'themeChanged', callback: () => void): void
}

interface Window {
  Telegram?: { WebApp?: TelegramWebApp }
}
