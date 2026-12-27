# Rio Santa Maria Dom Pedrito

Site para celular que mostra o nível do rio Santa Maria em Dom Pedrito (RS), se está subindo ou baixando e o que fazer em caso de enchente.

**Versão de teste.** Ainda não validada pela Defesa Civil de Dom Pedrito e não substitui as ordens dela. Em perigo, ligue 193.

## De onde vêm os números

| Fonte | Papel | O que mede |
|---|---|---|
| [SACE, Serviço Geológico do Brasil](https://sace.sgb.gov.br/niveis/relatorio.php?bacia=uruguai&pm=68&s=328&sr=327) | oficial | nível na régua, em cm, a cada 15 minutos; chega em lotes, cerca de uma vez por hora |
| [Defesa Civil RS, estação DCRS065](https://redehidrometeorologica.defesacivil.rs.gov.br/Estacao/DCRS-00065) | mais frequente | altitude da água, em metros, a cada 10 minutos, convertida para a régua do SACE |

Cotas do SACE: atenção 9,40 m, alerta 10,20 m, inundação 11,00 m.

Cores: verde (normal), amarelo (atenção), laranja (alerta) e vermelho (inundação), como na ISO 22324 e nos avisos da Defesa Civil RS. No nível normal a água é azul. Cinza quer dizer sem medição.

Qual leitura aparece no site:

- Sempre a mais nova das duas estações, na régua do SACE, com a hora em destaque. Se uma parar, a outra segue sozinha.
- Se as duas não batem (mais de 15 cm no mesmo horário, ou diferença que muda mais de 12 cm em 6 horas), fica o SACE, com aviso para considerar o nível mais alto.
- Se uma estação repete o mesmo número enquanto a outra anda, vale a outra, com aviso.
- A tendência (subindo, baixando, estável) e o gráfico usam uma linha só: o SACE e, depois da última medição dele, a Defesa Civil acertada pela régua dele.
- Leitura com mais de 1 hora ganha o aviso "Leitura atrasada". Com mais de 3 horas, o número sai da tela: "Sem medição recente".
- A página do público não diz de qual estação vem o número. Só avisa, sem citar nomes, quando um medidor trava ou quando os dois não batem. A origem completa aparece na área da equipe, e a fonte vai escrita nas imagens e na legenda para as redes.

A leitura da Defesa Civil é corrigida a cada coleta pela última hora em que as duas estações mediram, para a troca de estação não criar degrau. De 24 a 27/12/2026, ela ficou a até 5 cm da medição do SACE; com o rio acima de 10,20 m, a até 3 cm, mesmo com o SACE 3 horas atrasado.

## Como funciona

- `coletor/coleta.py` lê as duas fontes e grava `dados.json`. Se uma falhar, mantém a última medição boa com a hora original.
- `coletor/monta.py` prepara a pasta do site: a página do público e a área da equipe, com senha.
- `coletor/historico.py` guarda todas as medições do SACE em `historico/`, uma vez por dia. O SACE só mostra cerca de 15 dias.
- `.github/workflows/atualiza.yml` roda a coleta a cada 10 minutos e atualiza o site. Cada execução chama a próxima; o agendador do GitHub, que atrasa muito em repositório novo, só recomeça a corrente se ela parar. Para desligar: aba Actions, "Atualiza o nível do rio", menu "...", "Disable workflow".
- `.github/workflows/historico.yml` guarda o histórico e falha se o SACE parar por mais de 12 horas, o que gera um e-mail para o dono do repositório.

A página busca dados novos a cada 2 minutos enquanto está aberta e abre sem internet com a última medição recebida.

## O que dá para mudar em `site/index.html`

No bloco `CFG`, no começo do arquivo:

- `teste`: mude para `false` quando a Defesa Civil validar.
- `whatsapp` e `whatsappNome`: número que recebe os pedidos de ajuda. Hoje é o da Defesa Civil de Dom Pedrito, publicado pela Prefeitura.
- `cadastroConfirmado`: mude para `true` se a Defesa Civil quiser receber também avisos de "a água chegou aqui" e cadastros por endereço. Até lá, só o pedido de ajuda aparece.

## Área da equipe

O endereço do site com `/equipe` no fim abre a área da Defesa Civil e da Prefeitura: imagens para redes, legenda, cartaz, QR code, código para o site da Prefeitura e a situação das duas estações. A página do público não traz nada disso, nem no código.

A senha fica guardada no GitHub, em Settings, Secrets and variables, Actions, com o nome `SENHA_EQUIPE`. Ela nunca aparece nos arquivos nem nos registros. Com ela, a página sai cifrada e só abre com a senha.

- **Trocar:** nessa mesma tela, no lápis ao lado de `SENHA_EQUIPE`. Vale na atualização seguinte, em cerca de 10 minutos, e todos os aparelhos pedem a senha nova.
- **Tirar:** apague o `SENHA_EQUIPE`. A área volta a abrir sem senha.
- **Esqueceu:** o GitHub não mostra a senha guardada. Troque por outra.

É uma senha só, igual para toda a equipe. Use uma longa: quem baixar a página pode tentar adivinhar sem limite de vezes. Este código é público, e ali só há ferramentas feitas com dados públicos: não coloque pedidos de ajuda nem dados de pessoas nessa área.

## Pedido de ajuda

O endereço do site com `#ajuda` no fim abre direto no pedido de ajuda. Um toque pega a localização e abre o WhatsApp com a mensagem pronta; quem envia é a pessoa. A localização vale por 2 minutos; depois disso, o site pega outra, porque a pessoa pode ter mudado de lugar. Se o erro passar de 100 m, a mensagem também pede o endereço. Sem resposta do celular em 15 segundos, ou com um segundo toque no botão, o WhatsApp abre sem ela. O mapa e o endereço vão no fim da mensagem: na tela do celular só o fim aparece, e é ali que o cursor fica.

## Placas com QR code

O QR geral leva só o endereço do site. O de uma placa leva também o código do lugar: `?p=codigo`. Quem lê vê aquele ponto e avisa que a água chegou sem escrever o endereço.

Os pontos ficam em `site/pontos.json`:

```json
[{"id": "escola-1", "nome": "Nome do lugar", "cota_cm": 1150}]
```

`cota_cm` é o nível do rio, na régua do SACE, em que a água chega ali. Só preencha com medição ou marca de enchente conferida; sem isso, use `null`. Cada ponto da lista ganha a sua placa em "Compartilhe", no próprio site.

O site não guarda dados de ninguém. As mensagens abrem no WhatsApp da própria pessoa, com o texto pronto e, se ela permitir, a localização.

## Testes

```
python3 -m unittest testes/test_coleta.py testes/test_monta.py
```

Fontes Barlow e Barlow Condensed sob licença OFL (`site/fontes/LICENCA-OFL.txt`). Gerador de QR code de Kazuhiko Arase, licença MIT (`site/qrcode.js`).
