/** Типы Telegram WebApp SDK, которые использует приложение. */
interface TelegramWebAppUser {
  id: number
  first_name: string
  last_name?: string
  username?: string
  photo_url?: string
}

interface TelegramWebApp {
  initData: string
  initDataUnsafe?: { user?: TelegramWebAppUser }
  ready(): void
  expand(): void
  showScanQrPopup?: (
    params: { text?: string },
    callback: (text: string) => boolean,
  ) => void
  closeScanQrPopup?: () => void
}

interface Window {
  Telegram?: { WebApp?: TelegramWebApp }
}
