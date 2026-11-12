import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { toast } from 'sonner'
import { api, type ItemRegistro, type Papel, type Usuario } from '../api'
import { dataHora } from '../formato'
import { Aviso, Botao, Carregando, Cartao, Etiqueta } from '../ui'

const CAMPO = 'h-10 rounded-xl border border-borda bg-superficie px-3 text-[15px] outline-none focus:border-acento'

export function Usuarios() {
  const qc = useQueryClient()
  const { data: usuarios, isPending, error } = useQuery({
    queryKey: ['usuarios'], queryFn: () => api.get<Usuario[]>('/api/usuarios'),
  })
  const { data: registro } = useQuery({
    queryKey: ['registro'], queryFn: () => api.get<ItemRegistro[]>('/api/registro?limite=50'),
  })
  const atualizar = () => qc.invalidateQueries({ queryKey: ['usuarios'] }).then(() =>
    qc.invalidateQueries({ queryKey: ['registro'] }))

  const alterar = useMutation({
    mutationFn: ({ email, ...dados }: { email: string; papel?: Papel; ativo?: boolean }) =>
      api.patch<Usuario>(`/api/usuarios/${encodeURIComponent(email)}`, dados),
    onSuccess: (u) => { toast.success(`${u.email} atualizado`); void atualizar() },
    onError: (e) => toast.error(e.message),
  })

  const [email, setEmail] = useState('')
  const [papel, setPapel] = useState<Papel>('auditor')
  const adicionar = useMutation({
    mutationFn: () => api.post<Usuario>('/api/usuarios', { email, papel }),
    onSuccess: (u) => { toast.success(`${u.email} cadastrado como ${u.rotulo_papel.toLowerCase()}`); setEmail(''); void atualizar() },
    onError: (e) => toast.error(e.message),
  })

  function enviar(e: FormEvent) {
    e.preventDefault()
    adicionar.mutate()
  }

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="titulo text-[28px] font-semibold">Usuários</h1>
        <p className="text-texto-2">Só entra quem estiver cadastrado aqui e ativo. Desativar corta o acesso na hora.</p>
      </header>

      <Cartao className="p-5">
        <form onSubmit={enviar} className="flex flex-wrap items-end gap-3">
          <label className="flex min-w-64 flex-1 flex-col gap-1 text-sm">
            E-mail da conta Google
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)}
                   placeholder="nome@saude.df.gov.br" className={CAMPO} />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            Papel
            <select value={papel} onChange={(e) => setPapel(e.target.value as Papel)} className={CAMPO}>
              <option value="auditor">Auditor</option>
              <option value="admin">Administrador</option>
            </select>
          </label>
          <Botao type="submit" disabled={adicionar.isPending}>Cadastrar</Botao>
        </form>
      </Cartao>

      {isPending && <Carregando />}
      {error && <Aviso titulo="Não foi possível carregar" estado="erro">{error.message}</Aviso>}
      {usuarios && (
        <Cartao>
          <ul>
            {usuarios.map((u) => (
              <li key={u.email} className="flex flex-wrap items-center gap-3 border-b border-borda/40 px-5 py-3 last:border-0">
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{u.nome || u.email}</p>
                  <p className="text-xs text-texto-2">
                    {u.nome ? `${u.email} · ` : ''}último acesso {dataHora(u.ultimo_acesso)}
                  </p>
                </div>
                <Etiqueta estado={u.papel === 'admin' ? 'acento' : 'neutro'}>{u.rotulo_papel}</Etiqueta>
                {!u.ativo && <Etiqueta estado="erro">Desativado</Etiqueta>}
                {u.protegido ? (
                  <span className="text-xs text-texto-2">Definido na configuração</span>
                ) : (
                  <div className="flex gap-2">
                    <Botao tipo="secundario" tamanho="pequeno" disabled={alterar.isPending}
                           onClick={() => alterar.mutate({ email: u.email, papel: u.papel === 'admin' ? 'auditor' : 'admin' })}>
                      Tornar {u.papel === 'admin' ? 'auditor' : 'administrador'}
                    </Botao>
                    <Botao tipo={u.ativo ? 'perigo' : 'secundario'} tamanho="pequeno" disabled={alterar.isPending}
                           onClick={() => alterar.mutate({ email: u.email, ativo: !u.ativo })}>
                      {u.ativo ? 'Desativar' : 'Reativar'}
                    </Botao>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </Cartao>
      )}

      {registro && registro.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="titulo text-lg font-semibold">Registro de ações</h2>
          <Cartao>
            <ul className="text-sm">
              {registro.map((r, n) => (
                <li key={n} className="flex flex-wrap gap-x-3 border-b border-borda/40 px-5 py-2.5 last:border-0">
                  <span className="num text-texto-2">{dataHora(r.em)}</span>
                  <span className="font-medium">{r.acao}</span>
                  <span className="text-texto-2">{r.por}{r.detalhe ? ` · ${r.detalhe}` : ''}</span>
                </li>
              ))}
            </ul>
          </Cartao>
        </section>
      )}
    </div>
  )
}
