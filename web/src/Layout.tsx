import { Menu } from '@base-ui/react/menu'
import { useQueryClient } from '@tanstack/react-query'
import clsx from 'clsx'
import { NavLink, Outlet } from 'react-router'
import { toast } from 'sonner'
import { api, type Contrato, type Sessao } from './api'
import { contratoAtual, useContratoEscolhido, useContratos } from './sessao'

function iniciais(nome: string | null, email: string) {
  const palavras = (nome || email).match(/\p{L}+/gu) ?? ['?']
  return ((palavras[0]?.[0] ?? '') + (palavras.length > 1 ? palavras[palavras.length - 1][0] : '')).toUpperCase()
}

const ITEM =
  'flex h-9 items-center gap-2 rounded-lg px-3 text-sm outline-none cursor-default ' +
  'data-[highlighted]:bg-acento-suave data-[highlighted]:text-acento'

export function Layout({ sessao }: { sessao: Sessao }) {
  const u = sessao.usuario!
  const qc = useQueryClient()
  const { data: contratos } = useContratos(true)
  const { id, escolher } = useContratoEscolhido()
  const contrato = contratoAtual(contratos, id)

  async function sair() {
    await api.post('/api/auth/sair')
    qc.clear()
    window.location.assign('/')
  }

  async function verComo(papel: string) {
    await api.post('/api/auth/local', { papel })
    await qc.invalidateQueries()
    toast.success(papel === 'admin' ? 'Vendo como administrador' : 'Vendo como auditor')
  }

  const abas = [
    { para: '/', rotulo: 'Competências', fim: true },
    ...(sessao.permissoes.gerenciar_usuarios ? [{ para: '/usuarios', rotulo: 'Usuários', fim: false }] : []),
  ]

  return (
    <div className="min-h-dvh">
      {sessao.modo_local && (
        <div className="bg-alerta-suave text-alerta text-center text-xs font-medium py-1.5">
          Modo local, sem login · vendo como {u.rotulo_papel.toLowerCase()}
        </div>
      )}
      <header className="vidro sticky top-0 z-20 border-b border-borda/60">
        <div className="mx-auto flex h-14 max-w-6xl items-center gap-6 px-6">
          <div className="flex min-w-0 flex-col leading-tight">
            <span className="text-[15px] font-semibold titulo">Fiscalização de Contratos</span>
            {contrato && <SeletorContrato contrato={contrato} contratos={contratos ?? []} escolher={escolher} />}
          </div>
          <nav className="flex gap-1" aria-label="Seções">
            {abas.map((a) => (
              <NavLink
                key={a.para}
                to={a.para}
                end={a.fim}
                className={({ isActive }) =>
                  clsx('rounded-full px-3.5 h-8 inline-flex items-center text-sm',
                    isActive ? 'bg-acento-suave text-acento font-medium' : 'text-texto-2 hover:text-texto')
                }
              >
                {a.rotulo}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto">
            <Menu.Root>
              <Menu.Trigger
                aria-label="Conta"
                className="pressionavel grid size-9 place-items-center rounded-full bg-acento text-white text-sm font-semibold cursor-pointer"
              >
                {iniciais(u.nome, u.email)}
              </Menu.Trigger>
              <Menu.Portal>
                <Menu.Positioner sideOffset={8} align="end">
                  <Menu.Popup className="flutuante z-30 min-w-60 rounded-xl border border-borda/60 bg-superficie p-1.5 shadow-xl outline-none">
                    <div className="px-3 py-2">
                      <p className="text-sm font-medium">{u.nome || u.email}</p>
                      <p className="text-xs text-texto-2">{u.email} · {u.rotulo_papel}</p>
                    </div>
                    <Menu.Separator className="my-1 h-px bg-borda/60" />
                    {sessao.modo_local && (
                      <Menu.RadioGroup value={u.papel} onValueChange={(v) => void verComo(String(v))}>
                        <Menu.GroupLabel className="px-3 pt-1 pb-0.5 text-xs text-texto-2">Ver como</Menu.GroupLabel>
                        {(['admin', 'auditor'] as const).map((p) => (
                          <Menu.RadioItem key={p} value={p} className={ITEM}>
                            <Menu.RadioItemIndicator keepMounted className="w-4 text-acento data-[unchecked]:invisible">
                              ✓
                            </Menu.RadioItemIndicator>
                            {p === 'admin' ? 'Administrador' : 'Auditor'}
                          </Menu.RadioItem>
                        ))}
                        <Menu.Separator className="my-1 h-px bg-borda/60" />
                      </Menu.RadioGroup>
                    )}
                    {!sessao.modo_local && (
                      <Menu.Item className={ITEM} onClick={() => void sair()}>
                        Sair
                      </Menu.Item>
                    )}
                  </Menu.Popup>
                </Menu.Positioner>
              </Menu.Portal>
            </Menu.Root>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Outlet context={{ sessao, contrato }} />
      </main>
    </div>
  )
}

function SeletorContrato({ contrato, contratos, escolher }: {
  contrato: Contrato
  contratos: Contrato[]
  escolher: (id: number) => void
}) {
  const texto = `${contrato.hospital} · Contrato ${contrato.numero}`
  if (contratos.length < 2) return <span className="truncate text-xs text-texto-2">{texto}</span>
  return (
    <Menu.Root>
      <Menu.Trigger className="truncate text-left text-xs text-texto-2 hover:text-texto cursor-pointer">
        {texto} ▾
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Positioner sideOffset={6} align="start">
          <Menu.Popup className="flutuante z-30 min-w-72 rounded-xl border border-borda/60 bg-superficie p-1.5 shadow-xl outline-none">
            <Menu.RadioGroup value={contrato.id} onValueChange={(v) => escolher(Number(v))}>
              {contratos.map((c) => (
                <Menu.RadioItem key={c.id} value={c.id} className={ITEM}>
                  {c.hospital} · {c.numero}
                </Menu.RadioItem>
              ))}
            </Menu.RadioGroup>
          </Menu.Popup>
        </Menu.Positioner>
      </Menu.Portal>
    </Menu.Root>
  )
}
