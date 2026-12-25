# Crescimento, entregas e satisfação na Olist

FIAP · Pós-Tech · Tech Challenge da Fase 1  
**Estratégia analítica para a camada Gold** · Versão 2.0 · 25/12/2026

## 1. Decisão de negócio

> Em quais estados a Olist deveria priorizar melhorias na entrega para sustentar o crescimento das vendas e reduzir a insatisfação dos clientes?

**Recomendação aos investidores.** Atualizar os indicadores das rotas com destino ao Rio de Janeiro e, se o problema persistir, financiar um piloto limitado. Em 19 meses, o RJ registrou 1.453 atrasos, quase tantos quanto os 1.532 de SP, com menos de um terço das entregas elegíveis. De abril a julho de 2018, porém, a taxa fluminense ficou em 4,00%, próxima dos 3,98% nacionais. Essa recuperação torna essencial confirmar a oportunidade antes de investir.

A análise usa a [base pública da Olist, versão 2](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce/versions/2). A [arquitetura de dados](arquitetura_dados.md) descreve a reprodução das camadas. Este documento preserva as hipóteses da versão de 19/12/2026, registrada no commit `ae0310b`, e distingue o plano inicial das decisões tomadas após a análise.

## 2. Perguntas e hipóteses originais

| Eixo | Hipótese a investigar | Como avaliar | Decisão apoiada |
|---|---|---|---|
| Crescimento | A expansão das vendas se concentra em poucas UFs ou categorias. | Comparar o GMV de períodos equivalentes e decompor a variação em reais por mercado. | Identificar onde a expansão depende de poucos mercados. |
| Logística | Nos meses de maior volume, a proporção de atrasos aumenta. | Comparar pedidos, taxa de atraso e prazo mediano por mês, no total e dentro de cada UF. | Distinguir pressão operacional de mudanças na distribuição regional das vendas. |
| Satisfação | Entregas atrasadas apresentam maior frequência de notas 1 e 2. | Comparar pedidos pontuais e atrasados, por faixa de atraso, UF e mês. | Identificar onde a diferença de satisfação merece investigação. |
| Investimento | As maiores taxas de atraso e os maiores volumes de atrasos podem ocorrer em mercados diferentes. | Comparar as duas ordenações e simular a redução de atrasos nas UFs prioritárias. | Selecionar um piloto e definir como medir seu resultado. |

## 3. População e período

A Gold preserva os 99.441 pedidos com compras de 04/09/2016 a 17/10/2018. A análise agrupa os pedidos pelo mês de compra, inclusive quando a entrega ocorreu em outro mês. A UF do cadastro do cliente (`customer_state`) aproxima o destino, sem exigir correspondência de CEP.

**Janela principal.** Usamos janeiro de 2017 a julho de 2018. Os meses observados de 2016 somam apenas 329 pedidos e novembro não tem compras registradas. Setembro e outubro de 2018 somam 20 pedidos, nenhum entregue. Agosto de 2018 teve 6.512 pedidos e boa cobertura. Por prudência, reservamos esse último mês de volume expressivo para testar a sensibilidade ao tempo de acompanhamento. O corte em julho é uma escolha analítica. Os 25 meses com compras permanecem disponíveis em `gold_monthly_performance`.

**Comparação entre anos.** Comparamos janeiro a julho de 2017 com janeiro a julho de 2018. A comparação adicional de abril a julho nos dois anos verifica se a diferença logística persistiu após os picos de fevereiro e março de 2018.

| População na janela principal | Pedidos | Uso |
|---|---:|---|
| Todos os status | 92.580 | Demanda |
| Entregues | 89.860 | GMV e ticket médio |
| Entregues com pontualidade conhecida | 89.852 | Taxa de atraso |
| Elegíveis para pontualidade com nota válida | 89.230 | Comparação de satisfação |
| Com nota registrada na entrega ou depois | 84.763 | Análise de sensibilidade temporal |

Os oito entregues sem data de recebimento ficam fora da pontualidade. Dos elegíveis, 622 não têm nota válida. Entre os avaliados, 4.467 responderam antes da entrega. Cada linha da tabela é um subconjunto da anterior.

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

O diagnóstico identificou 547 pedidos com múltiplas avaliações no histórico, dos quais 202 tinham notas divergentes. A seção 7 compara a primeira e a última nota na análise nacional.

## 6. Tabelas publicadas na Gold

| Tabela | Uma linha por | Validação principal |
|---|---|---|
| `gold_orders` | Pedido | 99.441 identificadores únicos na versão 2, antes dos filtros analíticos. |
| `gold_order_items` | Item de pedido | 112.650 pares únicos de `order_id` e `order_item_id`. Conciliar o valor dos itens com o agregado por pedido. |
| `gold_monthly_performance` | Mês de compra | Reconciliar pedidos e GMV com a base de pedidos. Marcar meses elegíveis para comparação. |
| `gold_regional_performance` | UF de destino na janela selecionada | Reconciliar totais regionais com a mesma janela nacional e explicitar destinos ausentes. |

Guardar numeradores e denominadores das taxas nas tabelas agregadas. Recalcular os percentuais a partir dos totais quando combinar grupos. Para cruzar mês e UF, usar a base de pedidos.

Na janela principal, as quatro visões reconciliam **R$ 12.342.450,49** de GMV entregue em valores nominais. A base detalhada contém 105.031 itens nesse período. Cada visão representa o mesmo valor comercial. As informações disponíveis são insuficientes para calcular receita líquida, margem ou lucro da plataforma.

## 7. Evidências para as decisões

### Crescimento e concentração

Entre os dois períodos de janeiro a julho, o GMV entregue passou de R$ 2.438.756,43 para R$ 6.379.548,48 (+161,59%). O número de pedidos entregues cresceu 160,78% e o ticket médio variou 0,31%. A decomposição simétrica distribui igualmente a interação dos dois componentes. Multiplica a variação de cada componente pela média do outro nos dois períodos.

| Componente | Parcela da variação do GMV | Participação |
|---|---:|---:|
| Volume entregue | R$ 3.927.135,26 | 99,65% |
| Ticket médio | R$ 13.656,79 | 0,35% |
| **Total** | **R$ 3.940.792,05** | **100,00%** |

SP respondeu por 41,72% do aumento. Entre janeiro e julho de 2018, sete das 27 UFs e 18 dos 73 grupos de categorias bastaram para alcançar 80% do GMV em suas respectivas ordenações. A concentração das vendas e a contribuição para o crescimento medem aspectos distintos.

### Volume e pontualidade

Entre janeiro e julho, a taxa de atraso passou de 3,63% em 2017 para 7,94% em 2018. Na comparação de abril a julho, passou de 3,58% para 3,98%. O período escolhido altera a dimensão do problema.

A correlação de Spearman entre volume entregue e taxa de atraso foi 0,546 nos 19 meses e 0,112 nas 18 variações mensais. Ao retirar um mês por vez, a correlação em níveis variou de 0,480 a 0,633. A associação entre os níveis mensais oferece pouca base para atribuir a piora ao crescimento do volume. Prazos prometidos, rotas e tempos de transporte também merecem investigação.

### Atraso e satisfação

| Situação | Pedidos avaliados | Notas 1 ou 2 | Frequência |
|---|---:|---:|---:|
| No prazo | 83.237 | 7.807 | 9,38% |
| Atraso de 1 a 3 dias | 1.644 | 553 | 33,64% |
| Atraso de 4 a 7 dias | 1.626 | 1.101 | 67,71% |
| Atraso de 8 dias ou mais | 2.723 | 2.163 | 79,43% |
| **Todos os atrasados** | **5.993** | **3.817** | **63,69%** |

A diferença foi de **54,31 pontos percentuais** (IC de 95% de 53,08 a 55,55). A frequência de notas negativas entre atrasados foi 6,79 vezes a dos pontuais (IC de 95% de 6,60 a 6,99). A cobertura de notas foi de 97,64% entre atrasados e 99,43% entre pontuais.

Para calcular a incerteza, o notebook 07 reuniu pedidos ligados pelo mesmo consumidor ou identificador de avaliação em 86.372 grupos. A regressão logística ajustada por UF e mês de compra estimou probabilidades médias de 61,01% com atraso e 9,46% no prazo, uma diferença de 51,55 pontos percentuais. O ajuste considera apenas os fatores incluídos no modelo.

| Recorte analisado | Avaliados | Negativas no prazo | Negativas com atraso | Diferença |
|---|---:|---:|---:|---:|
| Última nota, janela principal | 89.230 | 9,38% | 63,69% | 54,31 p.p. |
| Primeira nota | 89.230 | 9,37% | 63,62% | 54,25 p.p. |
| Resposta na entrega ou depois | 84.763 | 9,36% | 20,09% | 10,73 p.p. |
| Inclusão de agosto de 2018 | 95.560 | 9,25% | 62,42% | 53,17 p.p. |

**O momento da avaliação muda a interpretação.** Entre os 3.817 atrasados com nota negativa, 3.463 receberam a nota após o vencimento do prazo e antes da entrega. Restringir a comparação às respostas na entrega ou depois altera quem permanece na amostra. A redução da diferença para 10,73 pontos percentuais não mede uma mudança de opinião dos mesmos consumidores.

## 8. Escolha do destino do piloto

**Plano original.** Ordenar por volume de atrasos e comparar cada UF com a taxa nacional. Esse critério, usado no notebook 06, coloca SP em primeiro lugar, com 1.532 atrasos em 37.235 entregas elegíveis (4,11%).

**Decisão após a análise.** Para selecionar o piloto, o notebook 08 restringiu a seleção às UFs com taxa de atraso superior à taxa nacional ponderada, calculada por 6.138 atrasos em 89.852 entregas elegíveis (6,83%). Ordenou essas UFs pelo número de pedidos atrasados com nota 1 ou 2, do maior para o menor, usando o GMV entregue para desempate. Essa regra privilegia mercados com pior pontualidade relativa e grande volume de insatisfação registrada. A cobertura de avaliações pode afetar a ordenação.

O RJ teve 1.035 pedidos atrasados com nota negativa, ante 862 em SP. A figura 13 exibe as dez UFs com mais atrasos para comparação. A seleção do piloto considera as 27 UFs.

| Recorte | Taxa nacional | Taxa do RJ | Atrasados avaliados no RJ | Negativas entre eles | Posição do RJ |
|---|---:|---:|---:|---:|---:|
| Principal | 6,83% | 12,54% | 1.415 | 1.035 | 1º |
| Sem fevereiro e março de 2018 | 5,09% | 8,70% | 835 | 569 | 1º |
| Abril a julho de 2018 | 3,98% | 4,00% | 120 | 68 | 1º |
| Somente notas na entrega ou depois | 6,83% | 12,54% | 271 | 66 | 1º |

Em cada recorte temporal, a referência nacional foi recalculada. Na última linha, o filtro altera apenas as avaliações. A distância de aproximadamente 0,02 ponto percentual entre RJ e Brasil de abril a julho torna a seleção sensível ao limite adotado, apesar da primeira posição.

## 9. Cenários e critérios para investimento

Com o volume de entregas elegíveis constante, multiplicamos os atrasos observados pela meta de redução relativa. Os resultados abaixo são aproximações para os 19 meses. Os cenários estaduais estão contidos no nacional e devem ser lidos separadamente.

| Redução relativa | Atrasos a menos no Brasil | Atrasos a menos no RJ | Taxa simulada no RJ | Atrasos a menos em SP |
|---|---:|---:|---:|---:|
| 10% | 614 | 145 | 11,29% | 153 |
| 20% | 1.228 | 291 | 10,03% | 306 |
| 30% | 1.841 | 436 | 8,78% | 460 |

Se apenas o RJ atingisse a meta de 20%, mantendo as demais UFs constantes, a taxa nacional passaria de 6,83% para 6,51%. SP teria maior alcance em número de atrasos evitados sob a mesma redução relativa. A escolha do RJ depende do objetivo combinado de pontualidade e satisfação.

### Desenho proposto para o piloto

1. **Confirmar a oportunidade.** Atualizar os indicadores por rota, definir tamanho de amostra, prazo de observação e limite aceitável de custo por atraso evitado.
2. **Testar a logística.** Sortear rotas comparáveis entre operação habitual e uma alternativa de expedição ou transporte. Medir a taxa de atraso, o percentil 90 do prazo de entrega, a promessa ao consumidor e o custo por pedido.
3. **Testar a comunicação separadamente.** No RJ, 969 das 1.035 notas negativas entre atrasados foram registradas antes do recebimento. Entre pedidos ainda em espera após o vencimento, comparar a comunicação habitual com atualizações proativas. Manter a mesma regra de solicitação de avaliações e acompanhar notas, cobertura e contatos por pedido.
4. **Decidir sobre expansão.** Usar 20% de redução relativa como meta de planejamento logístico. Exigir melhora frente ao controle, considerar a incerteza na unidade de sorteio, verificar se o prazo prometido foi mantido e comparar o custo por atraso evitado com o limite definido pela gestão.

Os cenários dimensionam metas sobre dados históricos. Com apenas 19 meses na janela principal e forte variação no início de 2018, o projeto optou por apresentar simulações condicionais. Não foi validada uma previsão mensal. A associação observada entre atraso e nota não permite estimar quantas avaliações negativas seriam evitadas nem o retorno financeiro da intervenção.

## 10. Referências para reprodução

- [04 · Modelagem e reconciliação](../notebooks/04_modelagem_analitica.ipynb)
- [05 · Desempenho comercial](../notebooks/05_desempenho_comercial.ipynb)
- [06 · Eficiência logística](../notebooks/06_eficiencia_logistica.ipynb)
- [07 · Satisfação dos consumidores](../notebooks/07_satisfacao_consumidores.ipynb)
- [08 · Oportunidades de investimento](../notebooks/08_oportunidades_investimento.ipynb)
