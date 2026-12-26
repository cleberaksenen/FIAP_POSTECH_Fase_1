# Olist | Crescimento, entregas e satisfação no e-commerce brasileiro

**FIAP · Pós-Tech · Tech Challenge da Fase 1**  
Cleber Furtado Aksenen

[Projeto](#projeto) · [Arquitetura](#arquitetura) · [Modelo de dados](#modelo-de-dados) · [Indicadores](#indicadores) · [Repositório](#repositório) · [Execução](#execução) · [Resultados](#resultados)

## Projeto

Um pedido pode reunir vários produtos, vendedores e meios de pagamento. Para o consumidor, porém, existe uma promessa de entrega. Este projeto conecta as vendas à experiência de quem recebe o pedido para responder a uma pergunta de investimento.

> **Em quais estados a Olist deveria priorizar melhorias nas entregas para acompanhar o crescimento das vendas e reduzir a insatisfação dos clientes?**

O estudo acompanha o pedido desde a compra até a avaliação. A análise comercial identifica onde as vendas cresceram. A análise logística compara os prazos prometidos com as entregas realizadas. Por fim, as notas dos consumidores ajudam a selecionar mercados para um teste operacional.

| Escopo | Definição |
|---|---|
| Fonte | [Brazilian E-Commerce Public Dataset by Olist · versão 2](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce/versions/2) |
| Histórico | Compras de 4 de setembro de 2016 a 17 de outubro de 2018 |
| Unidade de análise | Pedido para entrega e satisfação, item para produto e categoria |
| Destino | Unidade da Federação (UF) do cadastro do cliente |
| Público | Investidores, acionistas e gestores de operações |

## Arquitetura

O projeto usa a **arquitetura Medalhão** em diretórios locais. Cada camada tem uma função e um conjunto de verificações. Os módulos Python constroem as tabelas. Os notebooks documentam as decisões, conferem os dados e produzem os gráficos.

```mermaid
flowchart TD
    A["Olist no Kaggle · versão 2"] --> B["Bronze · arquivos originais"]
    B --> C["Silver · dados tratados"]
    C --> D["Gold · pedidos e itens"]
    D --> E["Gold · meses e UFs"]
    D --> F["Análises por pedido e categoria"]
    E --> G["Comparações no tempo e por destino"]
    F --> H["Seleção de mercados para o piloto"]
    G --> H
    classDef bronze fill:#F9E6D2,stroke:#A05B24,color:#512F16
    classDef silver fill:#E6EDF5,stroke:#637C92,color:#19354B
    classDef gold fill:#FFF2CD,stroke:#B38924,color:#553D08
    classDef decision fill:#DBF1EC,stroke:#217D70,color:#10483F
    class B bronze
    class C silver
    class D,E gold
    class H decision
```

| Camada | O que fica armazenado | Como conferir |
|---|---|---|
| **Bronze** · [aquisição](src/download_data.py) | 9 CSVs originais em `data/bronze/` | Comparar nomes e tamanhos. O notebook 01 verifica o SHA-256 de cada cópia contra o cache da versão 2. |
| **Silver** · [tratamento](src/transform_data.py) | 10 tabelas Parquet em `data/silver/` | Conferir tipos, prefixos de CEP, chaves, vínculos transacionais e contagens após o tratamento. |
| **Gold** · [modelagem](src/build_gold.py) | 4 tabelas Parquet em `data/gold/` | Validar uma linha por chave, reconciliar valores em centavos e conferir o conteúdo após a gravação. |

Silver e Gold usam compressão Snappy. O arquivo [config.py](src/config.py) centraliza caminhos, versão da fonte, formatos e compressão. Os dados são reconstruídos localmente. O Git preserva a estrutura dos diretórios, o código, a documentação e as figuras.

## Modelo de dados

### Relacionamentos da Silver

A tabela `orders` conecta o cadastro do cliente aos itens, pagamentos e avaliações. A partir de cada item, é possível identificar o vendedor, o produto e sua categoria. O diagrama mostra as chaves usadas nas junções e a cardinalidade permitida pelo modelo.

```mermaid
erDiagram
    customers ||--o{ orders : "customer_id"
    orders ||--o{ order_items : "order_id"
    orders ||--o{ order_payments : "order_id"
    orders ||--o{ order_reviews : "order_id"
    products ||--o{ order_items : "product_id"
    sellers ||--o{ order_items : "seller_id"
    product_category_name_translation |o--o{ products : "product_category_name"
```

**Leitura do diagrama.** Cada item pertence a um pedido, a um produto e a um vendedor. Um pedido pode ter zero ou vários itens, pagamentos e registros de avaliação. Um produto pode ficar sem tradução de categoria. Nesse caso, a Gold conserva o nome original ou usa `sem_categoria` quando ele também está ausente.

| Tabela | O que uma linha representa | Chave usada |
|---|---|---|
| `customers` | Cadastro associado à compra | `customer_id` |
| `orders` | Pedido, inclusive cancelado | `order_id` |
| `order_items` | Item dentro de um pedido | `order_id` + `order_item_id` |
| `order_payments` | Registro de pagamento do pedido | `order_id` + `payment_sequential` |
| `order_reviews` | Vínculo entre avaliação e pedido | `review_id` + `order_id` |
| `products` | Produto do catálogo | `product_id` |
| `sellers` | Vendedor | `seller_id` |
| `product_category_name_translation` | Tradução de uma categoria | `product_category_name` |

**Identidade do consumidor.** A junção de pedidos com clientes usa `customer_id`. Para reconhecer compras do mesmo consumidor, usa-se `customer_unique_id`. Essa distinção também importa ao calcular a incerteza das estimativas de satisfação.

**Geolocalização.** As duas outras tabelas da Silver ficam fora das junções transacionais. `geolocation` preserva as combinações distintas de prefixo de CEP, coordenadas, município e UF. `geolocation_consolidated` reúne uma linha por `geolocation_zip_code_prefix`. Como um prefixo pode ter várias coordenadas, a junção direta com a tabela detalhada multiplicaria os pedidos. A análise regional usa `customers.customer_state` como aproximação do destino.

### Como a Gold preserva o valor de cada venda

Considere um pedido de **dois itens**, um de R$ 60 e outro de R$ 40, pago em **três transações**. Ao juntar diretamente itens e pagamentos por `order_id`, cada item apareceria três vezes. A soma dos preços passaria de R$ 100 para R$ 300.

Para evitar essa duplicação, o pipeline soma os itens e os pagamentos separadamente e seleciona uma nota por pedido. Em seguida, combina os três resumos com `orders` por junções à esquerda. A tabela de itens mantém os valores individuais para permitir análises por categoria.

| Tabela Gold | Uma linha por | Uso recomendado |
|---|---|---|
| `gold_orders` | Pedido | Contar pedidos, medir prazos e comparar avaliações |
| `gold_order_items` | Item do pedido | Distribuir o valor vendido entre produtos, categorias e vendedores |
| `gold_monthly_performance` | Mês de compra com movimento | Acompanhar evolução mensal e comparar períodos equivalentes |
| `gold_regional_performance` | UF de destino na janela principal | Comparar mercados e selecionar destinos para investigação |

As quatro tabelas são visões das mesmas vendas. Para conferir o valor total, compare as somas no mesmo período. Somar as quatro visões contaria cada venda quatro vezes.

## Indicadores

O mês de referência é o da **compra**. A janela principal vai de **janeiro de 2017 a julho de 2018**. O início esparso de 2016 e os meses finais com poucas compras ficaram fora da comparação. Agosto de 2018 foi reservado para uma análise de sensibilidade. Para comparar anos, usamos janeiro a julho de cada ano.

| Indicador | Regra de cálculo |
|---|---|
| GMV entregue | Soma dos preços dos itens de pedidos entregues, sem frete, em reais nominais. |
| Ticket médio | GMV entregue dividido pelos pedidos entregues com valor de itens disponível. |
| Prazo de entrega | Tempo entre compra e recebimento, em dias. A mediana descreve a entrega típica e o percentil 90 indica o prazo em que 90% das entregas ocorreram. |
| Taxa de atraso | Entregas após o dia prometido divididas pelas entregas com datas válidas. Receber no dia previsto conta como pontual. |
| Avaliações negativas | Pedidos com nota 1 ou 2 divididos pelos pedidos avaliados do grupo. A análise principal usa a última resposta válida por pedido. |
| Diferença de insatisfação | Percentual de notas negativas entre atrasados menos o percentual entre pontuais, em pontos percentuais. |

Uma compra entregue sem data de recebimento participa do GMV e fica fora da taxa de atraso. Uma entrega sem nota pode contribuir para a pontualidade e fica fora da análise de satisfação. Para combinar meses ou estados, recalculamos os percentuais a partir das contagens de cada grupo.

## Repositório

- [Arquitetura de dados](docs/arquitetura_dados.md) · inventário das camadas, regras de transformação e verificações de integridade.
- [Estratégia analítica](docs/estrategia_analitica.md) · hipóteses, seleção do período, análises de sensibilidade e critérios de investimento.
- [Módulos Python](src/) · configuração e construção das três camadas.
- [Galeria de figuras](reports/figures/) · gráficos produzidos pelos notebooks.

### Roteiro dos notebooks

| Etapa | Notebook | Conteúdo |
|---|---|---|
| Preparação | [00 · Ambiente](notebooks/00_validacao_ambiente.ipynb) | Versões, importações e diretórios |
| Aquisição | [01 · Dados de origem](notebooks/01_aquisicao_dados.ipynb) | Inventário e integridade dos CSVs |
| Diagnóstico | [02 · Qualidade](notebooks/02_qualidade_dados.ipynb) | Ausências, duplicidades e vínculos entre tabelas |
| Tratamento | [03 · Silver](notebooks/03_tratamento_dados.ipynb) | Transformações e armazenamento em Parquet |
| Modelagem | [04 · Gold](notebooks/04_modelagem_analitica.ipynb) | Chaves, períodos e reconciliação financeira |
| Vendas | [05 · Desempenho comercial](notebooks/05_desempenho_comercial.ipynb) | Volume, ticket e concentração das vendas |
| Entregas | [06 · Eficiência logística](notebooks/06_eficiencia_logistica.ipynb) | Prazos, atrasos e diferenças regionais |
| Experiência | [07 · Satisfação](notebooks/07_satisfacao_consumidores.ipynb) | Notas, regressão logística e momento da resposta |
| Decisão | [08 · Investimento](notebooks/08_oportunidades_investimento.ipynb) | Prioridades regionais, cenários e desenho do piloto |

## Execução

O ambiente de referência usa **Python 3.12** e Jupyter no VS Code. O projeto utiliza KaggleHub para aquisição, pandas e PyArrow para tratamento e armazenamento, NumPy e SciPy para análise estatística e Matplotlib e Seaborn para visualização. As versões estão fixadas em [requirements.txt](requirements.txt).

### Primeira instalação

Use um terminal com Git e Conda. A primeira aquisição requer acesso ao Kaggle.

```shell
git clone https://github.com/cleberaksenen/FIAP_POSTECH_Fase_1.git
cd FIAP_POSTECH_Fase_1
conda create -n fiap_fase1 python=3.12 -y
conda activate fiap_fase1
python -m pip install -r requirements.txt
python -m pip check
python -m src.config
```

### Construção das camadas

Execute os módulos na raiz do repositório. Nos notebooks, selecione o kernel `fiap_fase1`, reinicie o kernel a cada arquivo e execute as células em ordem.

1. **Bronze.** Execute o notebook 00 e rode `python -m src.download_data`. Confira os nove hashes no notebook 01 antes de continuar.
2. **Silver.** Rode o notebook 02 para reproduzir o diagnóstico. Execute o notebook 03 para gerar as tabelas tratadas. Para gerar a Silver apenas pelo terminal, use `python -m src.transform_data`.
3. **Gold.** Rode `python -m src.build_gold` e execute o notebook 04 para validar as quatro tabelas publicadas.
4. **Análises.** Execute os notebooks 05 a 08. Os gráficos são gravados em `reports/figures/`.

<details>
<summary><strong>Como conferir uma instalação existente sem regravar os dados</strong></summary>

Na raiz do projeto, execute os comandos abaixo.

```shell
conda activate fiap_fase1
python --version
python -m pip check
python -m src.config
```

Execute os notebooks 00 e 04 no mesmo ambiente. O notebook 04 verifica as chaves, o período e a conciliação do GMV. Nas bases de pedidos, itens e meses, use `in_window = True` para comparar a janela principal com a tabela regional. A tabela mensal mantém também os meses fora da janela.

</details>

## Resultados

A análise reúne **92.580 pedidos** e **105.031 itens** em 27 UFs nos 19 meses da janela principal. As quatro visões da Gold convergem para **R$ 12.342.450,49 em mercadorias entregues**, sem frete. A base não contém as comissões e os custos necessários para estimar o lucro da plataforma.

### 1. O crescimento veio do aumento do volume entregue

| Indicador | Jan–jul de 2017 | Jan–jul de 2018 | Variação |
|---|---:|---:|---:|
| Pedidos realizados | 18.637 | 47.479 | +154,76% |
| Pedidos entregues | 17.805 | 46.432 | +160,78% |
| GMV entregue | R$ 2.438.756,43 | R$ 6.379.548,48 | +161,59% |
| Ticket médio | R$ 136,97 | R$ 137,40 | +0,31% |

Do aumento de R$ 3,94 milhões no GMV, **99,65%** corresponderam ao crescimento do volume entregue. O ticket médio permaneceu próximo de R$ 137. Para sustentar as vendas, a operação precisou atender mais que o dobro de pedidos.

![Evolução mensal do GMV, dos pedidos entregues e do ticket médio](reports/figures/07_evolucao_comercial.png)

### 2. A piora da pontualidade se concentrou no início de 2018

De janeiro a julho, a taxa de atraso passou de **3,63% em 2017 para 7,94% em 2018**. Em março de 2018, atingiu 18,96%. Em junho, caiu para 1,16%. De abril a julho, a diferença entre os anos foi menor. A taxa ficou em 3,58% em 2017 e 3,98% em 2018.

![Volume entregue, atrasos e prazos por mês de compra](reports/figures/09_evolucao_logistica.png)

A variação entre meses de volumes semelhantes sugere investigar os prazos prometidos e o desempenho das rotas antes de atribuir os atrasos ao crescimento das vendas.

### 3. A experiência de esperar aparece nas avaliações

Das 89.860 compras entregues, 89.852 tinham datas válidas para medir pontualidade. Entre elas, 89.230 receberam nota. A frequência de notas 1 ou 2 passou de **9,38% nas entregas pontuais para 63,69% nas atrasadas**. Com oito dias ou mais de atraso, chegou a 79,43%.

![Percentual de notas 1 e 2 entre pedidos avaliados, por faixa de atraso](reports/figures/11_satisfacao_por_atraso.png)

Em 3.463 dos 3.817 pedidos atrasados com nota negativa, o consumidor respondeu depois que o prazo venceu e antes de receber a compra. Ao considerar apenas respostas registradas na entrega ou depois, a diferença entre atrasados e pontuais cai de 54,31 para 10,73 pontos percentuais. O filtro muda o grupo de respondentes. Esses dados não permitem concluir que os mesmos consumidores mudaram de opinião.

### 4. Onde testar uma melhoria?

| Destino | Entregas elegíveis | Atrasos | Taxa de atraso | Atrasados com nota 1 ou 2 |
|---|---:|---:|---:|---:|
| São Paulo | 37.235 | 1.532 | 4,11% | 862 |
| Rio de Janeiro | 11.587 | 1.453 | 12,54% | 1.035 |
| Brasil | 89.852 | 6.138 | 6,83% | 3.817 |

São Paulo concentrou o maior número de atrasos. O Rio de Janeiro teve quase tantos atrasos com menos de um terço das entregas elegíveis de SP. Entre as UFs com taxa acima da nacional, o RJ reuniu o maior número de pedidos atrasados com avaliação negativa nos quatro recortes examinados.

![Comparação das dez UFs com maior volume de atrasos por participação nas vendas, pontualidade e avaliações](reports/figures/13_matriz_priorizacao.png)

### Recomendação de investimento

**Atualizar o diagnóstico das rotas com destino ao Rio de Janeiro e financiar um piloto limitado se o problema persistir.** De abril a julho de 2018, a taxa do RJ chegou a 4,00%, próxima dos 3,98% nacionais. Essa recuperação torna decisiva a verificação com dados recentes.

| Frente | Intervenção a testar | Como avaliar |
|---|---|---|
| Logística | Comparar rotas semelhantes com e sem mudança de expedição ou transporte. | Medir atrasos, prazo prometido e custo por pedido. |
| Comunicação | Enviar atualizações proativas após o vencimento do prazo em um teste separado. | Comparar notas negativas e cobertura das avaliações, mantendo a mesma regra de solicitação. |

Uma redução relativa de 20% aplicada aos atrasos históricos do RJ equivaleria a **cerca de 291 atrasos a menos em 19 meses**. Essa simulação mantém o volume constante. A decisão de ampliar o piloto depende da melhora frente ao grupo de controle, da manutenção do prazo prometido e do custo por atraso evitado.
