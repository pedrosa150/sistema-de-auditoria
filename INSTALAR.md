# Instalar e atualizar o sistema (computador do auditor)

O sistema roda **só no seu computador**, sem login. Os dados dos pacientes ficam numa pasta sua, **fora** da pasta do
sistema e fora do OneDrive. As atualizações chegam pelo atalho **Atualizar sistema.cmd**, que antes faz uma cópia
de segurança de todos os bancos.

## Instalar (uma vez)

1. Tenha uma conta no GitHub e **aceite o convite** do repositório que o Pedro enviou.
2. Salve o **Instalar sistema.cmd** que o Pedro mandou e dê **duplo clique** nele (não use "Executar como
   administrador"). Se aparecer "O Windows protegeu o computador": **Mais informações › Executar assim mesmo**.
3. Digite o seu nome completo e, quando o navegador abrir, entre na sua conta do GitHub.

Ele instala o Git e o Python 3.12 (se faltarem), baixa a última versão liberada, configura a pasta dos dados e cria os
atalhos **Iniciar sistema** e **Atualizar sistema** na Área de Trabalho. Se parar no meio, rode de novo: ele continua de
onde parou e não apaga nada. Em computador gerenciado pela SES, a TI pode precisar instalar o Git e o Python.

## Instalar à mão (só se o instalador não funcionar)

1. **Instale o Git**: <https://git-scm.com/download/win> (pode aceitar todas as opções padrão).
2. **Instale o Python 3.12**: <https://www.python.org/downloads/release/python-31210/>
   (*Windows installer 64-bit*). Na primeira tela, marque
   **"Add python.exe to PATH"**.
3. **Aceite o convite** do repositório `pedrosa150/sistema-de-auditoria` que o Pedro enviou pelo GitHub.
4. Abra o **PowerShell** (menu Iniciar › "PowerShell") e rode, uma linha de cada vez:

   ```powershell
   cd $HOME
   git clone https://github.com/pedrosa150/sistema-de-auditoria.git sistema-glosa
   cd sistema-glosa
   git checkout (git tag --list "v*" --sort=-v:refname | Select-Object -First 1)
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

   Na primeira vez, o Git abre uma janela para entrar na sua conta do GitHub.
   - O `git checkout` coloca você na **última versão liberada**.
   - O aviso "detached HEAD" é normal.

5. Diga ao sistema **onde ficam os dados** e **o seu nome**. O nome aparece como autor das suas conferências e decisões.

   ```powershell
   setx FISCALIZACAO_DADOS "$HOME\fiscalizacao-dados\dados"
   setx FISCALIZACAO_USUARIO "Seu Nome Completo"
   ```

   **Feche o PowerShell** depois disso: as variáveis só valem em janelas novas.
   Se a pasta dos dados não existir, o sistema cria na primeira abertura.

## Usar

- Para abrir: duplo clique no atalho **Iniciar sistema** (ou em **Iniciar sistema.cmd**, na pasta `sistema-glosa`). O navegador abre sozinho em
  <http://127.0.0.1:8501>.
- Para fechar: feche a janela preta que abriu junto.
- No rodapé da barra lateral aparece a **versão** em uso. Informe essa versão ao Pedro quando mandar algum problema.

## Atualizar

1. **Feche o sistema** (a janela preta).
2. Duplo clique em **Atualizar sistema.cmd**.
3. Ele mostra a versão atual, a nova e **o que mudou**, e pede a sua confirmação (`s`).
4. Antes de trocar a versão, ele copia todos os bancos para as pastas `backups\` (uma no `acesso.db` e uma em cada contrato).
5. Abra o sistema de novo. Na primeira abertura depois de uma mudança de regras, ele **refaz os apontamentos das
   competências abertas**. Uma decisão que mudar de valor aparece como **"desatualizada"** na tela Validação, para
   você decidir de novo.

**Se algo der errado**, volte para a versão anterior. No PowerShell, dentro da pasta `sistema-glosa`:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\atualizar.ps1 -Voltar
```

Os bancos ficam como estão. As cópias de antes da atualização ficam em `backups\` (nome com
`antes_de_atualizar_<versão>`). Se precisar restaurar uma delas, fale com o Pedro.

## Cuidados

- **Não altere os arquivos do sistema.** A atualização recusa rodar se a pasta tiver alterações, para não apagar nada.
  Sugestões vão para o Pedro.
- **Nunca** coloque a pasta dos dados dentro do OneDrive, do Google Drive ou do Dropbox: são dados de saúde (LGPD).
- O modo sem login só funciona no seu computador (endereço 127.0.0.1). Não abra o sistema para a rede.
