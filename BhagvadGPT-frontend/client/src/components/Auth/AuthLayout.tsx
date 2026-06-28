import { ThemeSelector } from '@librechat/client';
import { TStartupConfig } from 'librechat-data-provider';
import { ErrorMessage } from '~/components/Auth/ErrorMessage';
import { TranslationKeys, useLocalize } from '~/hooks';
import SocialLoginRender from './SocialLoginRender';
import { BlinkAnimation } from './BlinkAnimation';
import { Banner } from '../Banners';
import Footer from './Footer';

function AuthLayout({
  children,
  header,
  isFetching,
  startupConfig,
  startupConfigError,
  pathname,
  error,
}: {
  children: React.ReactNode;
  header: React.ReactNode;
  isFetching: boolean;
  startupConfig: TStartupConfig | null | undefined;
  startupConfigError: unknown | null | undefined;
  pathname: string;
  error: TranslationKeys | null;
}) {
  const localize = useLocalize();

  const hasStartupConfigError = startupConfigError !== null && startupConfigError !== undefined;
  const DisplayError = () => {
    if (hasStartupConfigError) {
      return (
        <div className="mx-auto sm:max-w-sm">
          <ErrorMessage>{localize('com_auth_error_login_server')}</ErrorMessage>
        </div>
      );
    } else if (error === 'com_auth_error_invalid_reset_token') {
      return (
        <div className="mx-auto sm:max-w-sm">
          <ErrorMessage>
            {localize('com_auth_error_invalid_reset_token')}{' '}
            <a className="font-semibold text-amber-700 hover:underline" href="/forgot-password">
              {localize('com_auth_click_here')}
            </a>{' '}
            {localize('com_auth_to_try_again')}
          </ErrorMessage>
        </div>
      );
    } else if (error != null && error) {
      return (
        <div className="mx-auto sm:max-w-sm">
          <ErrorMessage>{localize(error)}</ErrorMessage>
        </div>
      );
    }
    return null;
  };

  return (
    <div
      className="relative flex min-h-screen flex-col overflow-hidden"
      style={{
        background: 'linear-gradient(135deg, #FFF8F0 0%, #FFECD2 30%, #FCE4C4 60%, #F8D4A8 100%)',
      }}
    >
      {/* Decorative corner ornaments */}
      <div
        style={{
          position: 'fixed',
          top: '20px',
          left: '20px',
          fontSize: '2rem',
          color: 'rgba(201, 150, 12, 0.15)',
          fontFamily: "'Tiro Devanagari Hindi', serif",
          pointerEvents: 'none',
          zIndex: 1,
        }}
      >
        ✦
      </div>
      <div
        style={{
          position: 'fixed',
          top: '20px',
          right: '20px',
          fontSize: '2rem',
          color: 'rgba(201, 150, 12, 0.15)',
          fontFamily: "'Tiro Devanagari Hindi', serif",
          pointerEvents: 'none',
          zIndex: 1,
        }}
      >
        ✦
      </div>

      <Banner />
      <BlinkAnimation active={isFetching}>
        <div className="mt-8 h-14 w-full bg-cover">
          <img
            src="assets/logo.svg"
            className="h-full w-full object-contain"
            alt={localize('com_ui_logo', { 0: startupConfig?.appTitle ?? 'BhagvadGPT' })}
            style={{ filter: 'drop-shadow(0 2px 8px rgba(201, 150, 12, 0.2))' }}
          />
        </div>
      </BlinkAnimation>
      <DisplayError />
      <div className="absolute bottom-0 left-0 md:m-4">
        <ThemeSelector />
      </div>

      <main className="flex flex-grow items-center justify-center px-4">
        <div
          className="w-authPageWidth overflow-hidden px-8 py-6 sm:max-w-md sm:rounded-2xl"
          style={{
            backgroundColor: 'rgba(255, 248, 240, 0.9)',
            backdropFilter: 'blur(16px)',
            boxShadow: '0 20px 60px rgba(139, 94, 26, 0.12), 0 8px 24px rgba(139, 94, 26, 0.08), 0 0 0 1px rgba(201, 150, 12, 0.1), inset 0 1px 0 rgba(255, 255, 255, 0.4)',
            border: '1px solid rgba(212, 160, 86, 0.15)',
            position: 'relative',
          }}
        >
          {/* Top ornamental border */}
          <div
            style={{
              position: 'absolute',
              top: 0,
              left: '15%',
              right: '15%',
              height: '2px',
              background: 'linear-gradient(90deg, transparent, rgba(201, 150, 12, 0.5), rgba(139, 26, 26, 0.3), rgba(201, 150, 12, 0.5), transparent)',
              borderRadius: '0 0 4px 4px',
            }}
          />

          {/* Ornamental divider above heading */}
          {!hasStartupConfigError && !isFetching && header && (
            <>
              <div
                style={{
                  textAlign: 'center',
                  fontSize: '1.2rem',
                  color: 'rgba(201, 150, 12, 0.35)',
                  letterSpacing: '8px',
                  marginBottom: '8px',
                  fontFamily: "'Tiro Devanagari Hindi', serif",
                }}
              >
                ❈ ✦ ❈
              </div>
              <h1
                className="mb-2 text-center text-3xl font-semibold"
                style={{
                  userSelect: 'none',
                  color: '#2C1810',
                  fontFamily: "'Kurale', 'Georgia', serif",
                  textShadow: '0 1px 2px rgba(201, 150, 12, 0.1)',
                }}
              >
                {header}
              </h1>
              {/* Decorative divider below heading */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '10px',
                  margin: '4px 0 12px',
                }}
              >
                <div style={{ flex: 1, height: '1px', background: 'linear-gradient(to right, transparent, rgba(201, 150, 12, 0.3))' }} />
                <span style={{ color: 'rgba(201, 150, 12, 0.5)', fontSize: '0.7rem' }}>☸</span>
                <div style={{ flex: 1, height: '1px', background: 'linear-gradient(to left, transparent, rgba(201, 150, 12, 0.3))' }} />
              </div>
            </>
          )}
          {children}
          {!pathname.includes('2fa') &&
            (pathname.includes('login') || pathname.includes('register')) && (
              <SocialLoginRender startupConfig={startupConfig} />
            )}

          {/* Bottom ornamental border */}
          <div
            style={{
              position: 'absolute',
              bottom: 0,
              left: '15%',
              right: '15%',
              height: '2px',
              background: 'linear-gradient(90deg, transparent, rgba(201, 150, 12, 0.5), rgba(139, 26, 26, 0.3), rgba(201, 150, 12, 0.5), transparent)',
              borderRadius: '4px 4px 0 0',
            }}
          />
        </div>
      </main>

      {/* Sacred shloka below the form */}
      <div
        style={{
          textAlign: 'center',
          padding: '16px 24px',
          color: 'rgba(139, 94, 26, 0.4)',
          fontFamily: "'Tiro Devanagari Hindi', serif",
          fontSize: '0.85rem',
          fontStyle: 'italic',
          letterSpacing: '0.5px',
        }}
      >
        ॥ यदा यदा ही धर्मस्य ग्लानिर्भवति भारत ॥
      </div>

      <Footer startupConfig={startupConfig} />
    </div>
  );
}

export default AuthLayout;
