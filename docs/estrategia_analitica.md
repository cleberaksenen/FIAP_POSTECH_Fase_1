# Crescimento, entregas e satisfação na Olist

FIAP · Pós-Tech · Tech Challenge da Fase 1  
**Estratégia analítica para a camada Gold** · Versão 1.0 · 19/12/2026

## 1. Decisão de negócio

> Em quais estados a Olist deveria priorizar melhorias na entrega para sustentar o crescimento das vendas e reduzir a insatisfação dos clientes?

O relatório para investidores e acionistas vai avaliar se a operação logística acompanhou a evolução das vendas. Para recomendar onde iniciar um piloto, vamos combinar o tamanho do mercado, o número de pedidos atrasados e a frequência de avaliações negativas. Uma UF com poucos pedidos pode ter a maior taxa de atraso e ainda oferecer pouco alcance para uma intervenção.

A análise cobre os pedidos disponíveis na [base pública da Olist, versão 2](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce/versions/2). O documento define hipóteses e critérios antes da construção da Gold. Os resultados comerciais ainda serão apurados.

## 2. Perguntas e hipóteses

| Eixo | Hipótese a investigar | Como avaliar | Decisão apoiada |
|---|---|---|---|
| Crescimento | A expansão das vendas se concentra em poucas UFs ou categorias. | Comparar o GMV de períodos equivalentes e decompor a variação em reais por mercado. | Identificar onde a expansão depende de poucos mercados. |
| Logística | Nos meses de maior volume, a proporção de atrasos aumenta. | Comparar pedidos, taxa de atraso e prazo mediano por mês, no total e dentro de cada UF. | Distinguir pressão operacional de mudanças na distribuição regional das vendas. |
| Satisfação | Entregas atrasadas apresentam maior frequência de notas 1 e 2. | Comparar pedidos pontuais e atrasados, por faixa de atraso, UF e mês. | Identificar onde a diferença de satisfação merece investigação. |
| Investimento | As maiores taxas de atraso e os maiores volumes de atrasos podem ocorrer em mercados diferentes. | Comparar as duas ordenações e simular a redução de atrasos nas UFs prioritárias. | Selecionar um piloto e definir como medir seu resultado. |

## 3. População e período

- **Base de referência.** Preservar os 99.441 pedidos da Silver em `gold_orders`, inclusive cancelados e pedidos sem avaliação. Cada indicador terá seu próprio conjunto de pedidos elegíveis.
- **Calendário.** Agrupar pelo mês da compra, conforme `order_purchase_timestamp`. As compras observadas vão de 04/09/2016 a 17/10/2018. Antes de fixar a janela principal, verificar por mês o volume, a proporção de pedidos em aberto e a cobertura de entregas e avaliações. Registrar o primeiro e o último mês usados e justificar exclusões.
- **Comparabilidade.** Excluir meses parciais e meses sem acompanhamento suficiente das entregas das comparações de crescimento. Comparar os mesmos meses entre anos. Preservar os períodos excluídos nas tabelas para auditoria.
- **Geografia.** Usar `customer_state` como UF de destino aproximada. O cadastro do cliente permite incluir pedidos sem coordenadas. Usar a referência consolidada por CEP somente quando a UF for compatível e sinalizar conflitos.
- **Valores.** Apresentar reais nominais. O GMV mede o valor bruto das mercadorias nos pedidos elegíveis. A base não permite calcular a receita líquida, a margem ou o lucro da Olist.

## 4. Dicionário de indicadores

### Desempenho comercial

| Indicador | Regra de cálculo |
|---|---|
| Pedidos realizados | Contagem distinta de `order_id` em todos os status. |
| Pedidos entregues | Contagem distinta de pedidos com `order_status = delivered`. |
| GMV entregue | Soma de `order_items.price` nos pedidos entregues, sem frete. Para categorias, somar somente os itens da categoria. |
| Ticket médio de mercadorias | GMV entregue dividido pelos pedidos entregues com valor de itens disponível. Informar quantos ficaram sem valor. |
| Crescimento do GMV | `100 × (GMV atual / GMV de referência − 1)`. Usar o mês anterior ou o mesmo mês do ano anterior, identificando a comparação. |
| Participação no GMV | GMV da UF ou categoria dividido pelo GMV total do mesmo período, em percentual. Manter a categoria ausente em grupo próprio. |
| Peso do frete | `100 × soma do frete / (soma dos preços + soma do frete)` nos itens entregues com ambos os valores disponíveis. |

Somar o frete de `freight_value` separadamente. Usar `payment_value` para conciliação de pagamentos. Somar pagamentos ao valor dos itens duplicaria parte do valor comercial. Se o denominador for zero ou inexistente, exibir o indicador como indisponível.

### Logística e satisfação

| Indicador | Regra de cálculo |
|---|---|
| Prazo total | Entrega ao cliente menos compra. Apresentar média, mediana e percentil 90 em dias de 24 horas. |
| Processamento e transporte | Medir separadamente da aprovação até a entrega à transportadora e da transportadora até o cliente. |
| Taxa de atraso | `100 × pedidos entregues após a data prometida / pedidos entregues com datas de entrega e previsão válidas`. |
| Dias de atraso | Diferença entre as datas de calendário da entrega e da previsão. Resumir a magnitude apenas entre atrasados. |
| Cobertura de avaliações | Percentual de pedidos elegíveis com uma nota válida selecionada. Calcular também por grupo de pontualidade. |
| Nota média | Média das notas selecionadas, com o mesmo peso para cada pedido avaliado. |
| Avaliações negativas | Percentual de pedidos avaliados com nota 1 ou 2. Nota 3 é intermediária. Notas 4 e 5 são positivas. |
| Diferença de insatisfação | Percentual de negativas entre atrasados menos o percentual entre pontuais, em pontos percentuais. |

**Exemplo de pontualidade.** Uma entrega às 18h do dia prometido conta como pontual, mesmo que a previsão esteja registrada à meia-noite. Comparar as datas de calendário evita classificar esse pedido como atrasado.

## 5. Regras de qualidade e integração

1. **Preservar um registro por pedido.** Agregar itens e pagamentos separadamente por `order_id`. Consolidar avaliações antes de conectar as três tabelas a pedidos por junções à esquerda. Validar a cardinalidade a cada etapa.
2. **Aplicar as restrições por indicador.** Para cada duração, exigir as duas datas e uma sequência válida. Uma inversão entre aprovação e envio invalida esse intervalo, mas pode deixar utilizável a comparação entre entrega e previsão. Registrar as exclusões por motivo, sem somar contagens sobrepostas.
3. **Separar status de evidência temporal.** Os oito pedidos entregues sem data de entrega entram na contagem comercial e ficam fora da pontualidade. Os seis cancelados com data de entrega permanecem classificados como cancelados.
4. **Selecionar uma avaliação por pedido.** Preservar na Silver todos os vínculos entre `review_id` e `order_id`. Na Gold, usar a nota válida da resposta mais recente por `review_answer_timestamp`. Com datas inconclusivas ou empate na última resposta, usar a nota apenas se as respostas candidatas concordarem. Sinalizar os demais casos e manter a nota ausente.
5. **Tratar ausências explicitamente.** Manter pedidos sem nota fora das médias e taxas de satisfação. Usar o nome original quando faltar tradução de categoria. Separar categoria ausente de categoria sem tradução.
6. **Evitar atribuições indevidas.** Um pedido pode ter vários vendedores e categorias. Para analisar notas ou atrasos por vendedor, começar pelos pedidos com um único vendedor e informar a cobertura. Aplicar o mesmo critério para categorias.

O diagnóstico identificou 547 pedidos com múltiplas avaliações, dos quais 202 tinham notas divergentes. Comparar a taxa de negativas obtida com a última resposta e com a primeira para verificar se a escolha altera as prioridades regionais.

## 6. Tabelas previstas na Gold

| Tabela | Uma linha por | Validação principal |
|---|---|---|
| `gold_orders` | Pedido | 99.441 identificadores únicos na versão 2, antes dos filtros analíticos. |
| `gold_order_items` | Item de pedido | 112.650 pares únicos de `order_id` e `order_item_id`. Conciliar o valor dos itens com o agregado por pedido. |
| `gold_monthly_performance` | Mês de compra | Reconciliar pedidos e GMV com a base de pedidos. Marcar meses elegíveis para comparação. |
| `gold_regional_performance` | UF de destino na janela selecionada | Reconciliar totais regionais com a mesma janela nacional e explicitar destinos ausentes. |

Guardar numeradores e denominadores das taxas nas tabelas agregadas. Recalcular os percentuais a partir dos totais quando combinar grupos. Para cruzar mês e UF, usar a base de pedidos.

## 7. Priorização e recomendação executiva

Ordenar as UFs pelo **número de entregas atrasadas** e apresentar, ao lado, o GMV entregue, a taxa de atraso, a cobertura de avaliações e a diferença de insatisfação. Comparar cada UF com a taxa nacional da mesma janela. Examinar se o padrão persiste entre meses antes de recomendar um piloto.

| Situação observada | Ação a considerar | Indicador de acompanhamento |
|---|---|---|
| Muitos atrasos e processamento demorado | Testar mudanças na rotina de expedição dos vendedores. | Prazo mediano entre aprovação e envio. |
| Muitos atrasos e transporte demorado | Avaliar rotas e parceiros logísticos nos destinos mais afetados. | Percentil 90 do prazo de transporte e taxa de atraso. |
| Notas negativas frequentes mesmo em entregas pontuais | Investigar categorias e comentários antes de priorizar uma intervenção logística. | Taxa de negativas entre pedidos pontuais e cobertura de comentários. |

**Cenário ilustrativo.** Simular uma redução relativa de 10% nos atrasos, mantendo o volume de pedidos constante. Uma UF com 1.000 atrasos teria 100 atrasos a menos nesse cenário. O exercício estima o alcance operacional de uma meta. Para estimar retorno financeiro seriam necessários custos de intervenção, margens e evidência do efeito da mudança.

## 8. Limites da análise e comunicação

- Comparar a proporção de notas negativas entre entregas pontuais, atrasos de 1 a 3 dias, 4 a 7 dias e 8 dias ou mais. Mostrar os tamanhos dos grupos. Verificar separadamente as respostas registradas antes da entrega.
- Avaliações compartilhadas entre pedidos e compras repetidas podem gerar dependência. Verificar os vínculos por consumidor antes de estimar intervalos de confiança ou ajustar modelos. Interpretar as diferenças como associações.
- Considerar previsão mensal somente se houver histórico comparável para separar treino e teste em ordem temporal. Comparar o erro absoluto médio com uma previsão simples baseada no último mês. Relatar a incerteza e os limites do histórico.
- Apresentar no vídeo de até cinco minutos o crescimento observado, o principal gargalo, sua relação com as avaliações e uma recomendação mensurável. Restringir as conclusões ao período e à população observados.

## 9. Referências do projeto

- FIAP, *Tech Challenge — Fase 1*, páginas 2 a 5. O enunciado permite escolher a trilha analítica. As definições e os cenários deste documento são escolhas do projeto.
- [Arquitetura de dados](arquitetura_dados.md)
- [Diagnóstico de qualidade](../notebooks/02_qualidade_dados.ipynb)
- [Tratamento da camada Silver](../notebooks/03_tratamento_dados.ipynb)
- [Implementação das transformações](../src/transform_data.py)
