import type { Sessao } from '../api'
import { Aviso, Botao, Cartao } from '../ui'

export function Entrar({ sessao }: { sessao: Sessao }) {
  const negado = new URLSearchParams(window.location.search).get('acesso') === 'negado'
  return (
    <main className="grid min-h-dvh place-items-center px-6">
      <Cartao className="w-full max-w-sm p-8 text-center">
        <div className="mx-auto mb-5 grid size-14 place-items-center rounded-2xl bg-acento text-2xl text-white" aria-hidden>
          ✓
        </div>
        <h1 className="titulo text-2xl font-semibold">Fiscalização de Contratos</h1>
        <p className="mt-2 text-sm text-texto-2">Sistema de Apoio à Fiscalização · SES/DF</p>
        <div className="mt-6 flex flex-col gap-3 text-left">
          {negado && (
            <Aviso titulo="Acesso não autorizado" estado="erro">
              A sua conta não está cadastrada ou foi desativada. Fale com o administrador.
            </Aviso>
          )}
          {sessao.google ? (
            <Botao className="w-full" onClick={() => window.location.assign('/api/auth/entrar')}>
              Entrar com Google
            </Botao>
          ) : (
            <Aviso titulo="Login não configurado">
              Faltam GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET no servidor. Para usar neste computador sem login,
              rode a API com FISCALIZACAO_SEM_LOGIN=1.
            </Aviso>
          )}
        </div>
        <p className="mt-6 text-xs text-texto-2">Acesso restrito a pessoas autorizadas pelo administrador.</p>
      </Cartao>
    </main>
  )
}
