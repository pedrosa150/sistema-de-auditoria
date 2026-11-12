import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { Toaster } from 'sonner'
import { ErroApi } from './api'
import './index.css'
import { Layout } from './Layout'
import { Competencias } from './paginas/Competencias'
import { Entrar } from './paginas/Entrar'
import { Fechamento } from './paginas/Fechamento'
import { Usuarios } from './paginas/Usuarios'
import { useSessao } from './sessao'
import { Aviso, Carregando } from './ui'

const cliente = new QueryClient({
  defaultOptions: {
    queries: {
      // 401/403 não adianta repetir; outros erros, uma tentativa a mais
      retry: (falhas, erro) => !(erro instanceof ErroApi && [401, 403, 404].includes(erro.status)) && falhas < 1,
      refetchOnWindowFocus: false,
    },
  },
})

export function App() {
  const { data: sessao, isPending, error } = useSessao()
  if (isPending) return <Carregando />
  if (error || !sessao) {
    return (
      <div className="mx-auto max-w-md p-8">
        <Aviso titulo="Sem conexão com o servidor" estado="erro">{error?.message}</Aviso>
      </div>
    )
  }
  if (!sessao.usuario) return <Entrar sessao={sessao} />
  return (
    <Routes>
      <Route element={<Layout sessao={sessao} />}>
        <Route index element={<Competencias />} />
        <Route path="competencias/:id" element={<Fechamento />} />
        {sessao.permissoes.gerenciar_usuarios && <Route path="usuarios" element={<Usuarios />} />}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={cliente}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
      <Toaster position="bottom-right" richColors closeButton />
    </QueryClientProvider>
  </StrictMode>,
)
