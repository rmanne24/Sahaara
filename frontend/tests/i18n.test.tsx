import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { I18nProvider, translate, useI18n } from '@/lib/i18n'

function LanguageProbe() {
  const { t, lang, setLang } = useI18n()
  return (
    <div>
      <p data-testid="greeting">{t('home.greeting')}</p>
      <p data-testid="step">{t('home.stepOf', { step: 2, label: 'Checking documents' })}</p>
      <p data-testid="lang">{lang}</p>
      <button type="button" onClick={() => setLang('te')}>
        Telugu
      </button>
      <button type="button" onClick={() => setLang('hi')}>
        Hindi
      </button>
      <button type="button" onClick={() => setLang('en')}>
        English
      </button>
    </div>
  )
}

describe('translations', () => {
  it('returns the English string and fills placeholders', () => {
    expect(translate('en', 'home.greeting')).toBe('Namaste, Amma!')
    expect(translate('en', 'home.stepOf', { step: 2, label: 'Checking documents' })).toContain(
      'Checking documents',
    )
  })

  it('falls back to the key when a translation is missing', () => {
    expect(translate('te', 'this.key.does.not.exist')).toBe('this.key.does.not.exist')
  })

  it('switches language at runtime and persists the choice', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider>
        <LanguageProbe />
      </I18nProvider>,
    )

    expect(screen.getByTestId('lang')).toHaveTextContent('en')
    expect(screen.getByTestId('greeting')).toHaveTextContent('Namaste, Amma!')

    await user.click(screen.getByRole('button', { name: 'Telugu' }))
    expect(screen.getByTestId('lang')).toHaveTextContent('te')
    expect(screen.getByTestId('greeting')).toHaveTextContent('నమస్తే, అమ్మా!')
    expect(localStorage.getItem('sahaara.lang')).toBe('te')

    await user.click(screen.getByRole('button', { name: 'Hindi' }))
    expect(screen.getByTestId('greeting')).toHaveTextContent('नमस्ते, अम्मा!')

    await user.click(screen.getByRole('button', { name: 'English' }))
    expect(screen.getByTestId('greeting')).toHaveTextContent('Namaste, Amma!')
  })
})
