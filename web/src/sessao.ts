import { useQuery } from '@tanstack/react-query'
import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { api, type Contrato, type Sessao } from './api'

export function useSessao() {
  return useQuery({ queryKey: ['sessao'], queryFn: () => api.get<Sessao>('/api/sessao'), staleTime: 30_000 })
}

export function useContratos(ativo: boolean) {
  return useQuery({ queryKey: ['contratos'], queryFn: () => api.get<Contrato[]>('/api/contratos'), enabled: ativo })
}

/** Contrato escolhido (lembrado neste navegador; é só preferência, a API confere o acesso). */
export const useContratoEscolhido = create<{ id: number | null; escolher: (id: number) => void }>()(
  persist((set) => ({ id: null, escolher: (id) => set({ id }) }), { name: 'fiscalizacao.contrato' }),
)

export function contratoAtual(contratos: Contrato[] | undefined, escolhido: number | null): Contrato | undefined {
  if (!contratos?.length) return undefined
  return contratos.find((c) => c.id === escolhido) ?? contratos[0]
}
