# Arquitetura de dados do projeto Olist

FIAP · Pós-Tech · Tech Challenge da Fase 1

O projeto transforma os nove CSVs da [base pública da Olist, versão 2](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce/versions/2) em quatro tabelas analíticas. A arquitetura Medalhão separa a cópia da fonte (**Bronze**), os dados tratados (**Silver**) e os indicadores de negócio (**Gold**). O processamento ocorre localmente em Python.

| Camada | Diretório | Formato | Arquivos | Volume observado |
|---|---|---|---:|---:|
| Bronze | `data/bronze/` | CSV em UTF-8 | 9 | 126,19 MB |
| Silver | `data/silver/` | Parquet com Snappy | 10 | 53,07 MB |
| Gold | `data/gold/` | Parquet com Snappy | 4 | 26,96 MB |

Os volumes usam MB decimais e podem variar entre execuções. A Silver ocupa 57,94% menos espaço que a Bronze na execução de referência. Essa comparação inclui os efeitos da deduplicação, das mudanças de estrutura e da compressão.

## 1. Fluxo dos dados

```mermaid
flowchart TD
    A["KaggleHub · Olist v2"] --> B["Cache local da versão 2"]
    B --> C["Bronze · 9 CSVs originais"]
    B --> D["01 · Comparar inventário e SHA-256"]
    C --> D
    D --> E["02 · Diagnosticar a qualidade"]
    C --> F["03 · Transformar e validar"]
    E -.->|Orienta as regras| F
    F --> G["Silver · 10 tabelas"]
    G --> H["04 · Construir e reconciliar a Gold"]
    H --> I["Pedidos e itens"]
    H --> J["Desempenho mensal e regional"]
    I --> K["05 a 08 · Análises de negócio"]
    J --> K
    K --> L["Gráficos em reports/figures"]
    classDef bronze fill:#FBEAD7,stroke:#A45F19,color:#482B10
    classDef silver fill:#E9EFF5,stroke:#60758B,color:#193249
    classDef gold fill:#FFF3C4,stroke:#997313,color:#453510
    class C bronze
    class G silver
    class I,J gold
```

Os números identificam os notebooks. A seta tracejada indica que o diagnóstico orienta as regras de tratamento. O script de transformação lê os CSVs diretamente. A verificação dos hashes ocorre no notebook 01 e deve preceder o tratamento.

## 2. Como reproduzir o projeto

Use Python 3.12 e execute os comandos na raiz do repositório. O ambiente de referência usa Python 3.12.16. A primeira aquisição requer acesso ao Kaggle. Os caminhos, a versão do dataset, os formatos e a compressão ficam em [src/config.py](../src/config.py).

### Preparar o ambiente

No terminal com Conda, crie o ambiente apenas se ele ainda não existir.

```shell
conda create -n fiap_fase1 python=3.12 -y
conda activate fiap_fase1
python -m pip install -r requirements.txt
python -m pip check
python -m src.config
```

No VS Code, selecione o kernel `fiap_fase1`. Execute o [notebook 00](../notebooks/00_validacao_ambiente.ipynb) para conferir importações, versões e diretórios. Ao executar cada notebook, reinicie o kernel e rode as células em ordem.

### Construir e conferir as camadas

1. Execute `python -m src.download_data` para obter a Bronze. Rode o [notebook 01](../notebooks/01_aquisicao_dados.ipynb) para conferir o inventário e os nove hashes. O notebook também chama a aquisição e pode reutilizar o cache.
2. Execute o [notebook 02](../notebooks/02_qualidade_dados.ipynb) para examinar completude, duplicidades, chaves, domínios, datas e relacionamentos.
3. Execute `python -m src.transform_data` para gerar a Silver. O [notebook 03](../notebooks/03_tratamento_dados.ipynb) também executa a transformação e a gravação, além de comparar os volumes. Para gerar a Silver uma única vez durante a análise, use diretamente o notebook 03.
4. Execute `python -m src.build_gold` para publicar as quatro tabelas. Use o [notebook 04](../notebooks/04_modelagem_analitica.ipynb) para conferir os arquivos, as chaves, o período e os totais financeiros.
5. Execute os notebooks 05 a 08 indicados na seção 6 para reproduzir as análises e suas figuras.

O Git preserva os diretórios de dados com arquivos `.gitkeep`. O [controle de exclusões](../.gitignore) mantém os dados gerados e as credenciais locais fora do versionamento. As dependências estão em [requirements.txt](../requirements.txt).

## 3. Bronze · aquisição e integridade

O [módulo de aquisição](../src/download_data.py) solicita `olistbr/brazilian-ecommerce/versions/2` ao KaggleHub. Ele confere a origem, copia os arquivos ausentes e preserva arquivos locais de mesmo tamanho. Se o tamanho divergir, interrompe a execução.

O notebook 01 procura CSVs inesperados e compara o SHA-256 de cada cópia com a referência do cache. Essa etapa detecta também mudanças de conteúdo que preservam o tamanho. Na execução de referência, os nove arquivos coincidiram com o cache e continham **1.550.922 linhas** e **52 colunas somadas**. As linhas representam entidades diferentes.

Se houver divergência, suspenda o processamento. Confira a versão da fonte, preserve o arquivo divergente fora da Bronze para investigação e verifique a referência antes de repetir a aquisição e os testes.

## 4. Silver · tratamento e qualidade

O [módulo de transformação](../src/transform_data.py) padroniza tipos e prefixos de CEP, trata a geolocalização e acrescenta indicadores de qualidade. As contagens abaixo permitem distinguir mudanças na quantidade de linhas de mudanças na estrutura.

| Tabela | Linhas Bronze | Colunas Bronze | Linhas Silver | Colunas Silver | Chave ou granularidade na Silver |
|---|---:|---:|---:|---:|---|
| `customers` | 99.441 | 5 | 99.441 | 5 | `customer_id` |
| `orders` | 99.441 | 8 | 99.441 | 13 | `order_id` |
| `order_items` | 112.650 | 7 | 112.650 | 9 | `order_id` + `order_item_id` |
| `order_payments` | 103.886 | 5 | 103.886 | 9 | `order_id` + `payment_sequential` |
| `order_reviews` | 99.224 | 7 | 99.224 | 10 | `review_id` + `order_id` |
| `products` | 32.951 | 9 | 32.951 | 13 | `product_id` |
| `sellers` | 3.095 | 4 | 3.095 | 4 | `seller_id` |
| `product_category_name_translation` | 71 | 2 | 71 | 2 | `product_category_name` |
| `geolocation` | 1.000.163 | 5 | 738.332 | 5 | Uma combinação distinta dos cinco campos |
| `geolocation_consolidated` | — | — | 19.015 | 7 | `geolocation_zip_code_prefix` |

### Controles e exceções

- **Geolocalização.** A remoção de 261.831 linhas integralmente repetidas ainda deixa vários pontos por prefixo. A tabela consolidada oferece uma linha por prefixo de cinco dígitos e sinaliza oito prefixos associados a mais de uma UF. A Gold usa a UF do cadastro do cliente para definir o destino.
- **Avaliações.** Há 789 identificadores de avaliação associados a mais de um pedido. A chave composta preserva cada vínculo. Um mesmo pedido também pode ter várias avaliações.
- **Qualidade.** Dos 17 indicadores da Silver, 13 registraram ocorrências. Entre eles estão 1.359 envios anteriores à aprovação, nove pagamentos zerados e quatro produtos com peso não positivo. Um registro pode receber várias marcações.
- **Categorias.** Há 610 produtos sem categoria e outros 13 com categoria sem correspondência na tradução. A Gold conserva esses itens e usa, em ordem de preferência, a tradução, o nome original ou `sem_categoria`.

A validação confere contagens, completude e unicidade das chaves, prefixos de CEP e seis vínculos transacionais. Os pedidos devem apontar para clientes existentes. Os itens devem apontar para pedidos, produtos e vendedores existentes. Pagamentos e avaliações devem apontar para pedidos existentes. A cobertura das traduções é verificada separadamente.

## 5. Gold · modelagem e reconciliação

O [módulo de construção da Gold](../src/build_gold.py) verifica as dez tabelas Silver antes de gerar os indicadores. As contagens de referência são específicas da versão 2. Ao mudar de versão, revise essas contagens antes de executar o módulo.

| Arquivo Parquet | Linhas | Colunas | Unidade de análise e período |
|---|---:|---:|---|
| `gold_orders.parquet` | 99.441 | 43 | Um pedido do histórico, inclusive cancelados e pedidos sem itens |
| `gold_order_items.parquet` | 112.650 | 33 | Um item de pedido do histórico |
| `gold_monthly_performance.parquet` | 25 | 38 | Um mês com compras no histórico, com marcador `in_window` |
| `gold_regional_performance.parquet` | 27 | 38 | Uma UF de destino na janela principal |

### Como evitar dupla contagem

Itens, pagamentos e avaliações são resumidos separadamente por `order_id` antes da junção com pedidos. Cruzar diretamente dois itens com três pagamentos geraria seis linhas para um único pedido. A tabela de itens mantém o preço de cada item e recebe o contexto do pedido, do produto e do vendedor.

### Regras dos indicadores

| Indicador | Regra |
|---|---|
| GMV entregue | Soma dos preços dos itens de pedidos com status `delivered`, sem frete. Mede o valor das mercadorias entregues. Os dados disponíveis são insuficientes para apurar lucro ou receita líquida da Olist. |
| Ticket médio | GMV entregue dividido pelo número de pedidos entregues com valor de itens disponível. |
| Prazo de entrega | Tempo entre compra e recebimento em dias, com frações de dia. Durações negativas ficam ausentes. |
| Pontualidade | Considera entregues com recebimento e previsão disponíveis, recebimento a partir da compra e previsão a partir do dia da compra. Há atraso quando o dia do recebimento supera o dia prometido. |
| Taxa de atraso | Pedidos atrasados divididos pelas entregas elegíveis. Ao combinar grupos, recalcule a taxa pela soma dos numeradores e denominadores. |
| Nota por pedido | Última resposta válida de 1 a 5 por horário de resposta. Em caso de ordem incerta, a nota só é mantida se as candidatas concordarem. A primeira nota também fica disponível para comparação. |
| Avaliações negativas | Notas 1 ou 2 entre os pedidos avaliados no grupo. Para comparar pontualidade, restrinja a base aos pedidos elegíveis com nota válida. |

### Conferência do período e dos valores

A janela principal inclui compras de **janeiro de 2017 a julho de 2018**, inclusive. Filtre `purchase_month` nas duas bases detalhadas e selecione `in_window = True` na mensal. A tabela regional já está restrita à janela. Para comparar anos, use janeiro a julho de cada ano.

| Controle | Resultado de referência |
|---|---:|
| GMV entregue no histórico completo | R$ 13.221.498,11 |
| Pedidos na janela de 19 meses | 92.580 |
| Itens na janela | 105.031 |
| Pedidos entregues na janela | 89.860 |
| Entregas elegíveis para pontualidade | 89.852 |
| Atrasos entre as elegíveis | 6.138 (6,83%) |
| Entregas elegíveis com nota válida | 89.230 |
| GMV entregue na janela, em cada uma das quatro tabelas | R$ 12.342.450,49 |

O script reconcilia valores em centavos. Some `item_gmv_delivered` na tabela de itens e `gmv_delivered` nas demais. Compare os quatro resultados entre si. Somá-los contaria as mesmas vendas quatro vezes.

Antes da publicação, o módulo grava os arquivos em diretório temporário, verifica chaves, dimensões e compressão e compara os dados relidos com as tabelas em memória. Se ocorrer um erro de sistema durante as substituições, o módulo tenta restaurar os arquivos já trocados.

## 6. Análises e figuras

A [estratégia analítica](estrategia_analitica.md) registra as perguntas de negócio e os critérios iniciais. Os notebooks documentam as análises executadas. As [figuras](../reports/figures/) 01 a 05 apresentam o diagnóstico de qualidade e a figura 06 compara os volumes de armazenamento.

| Notebook | Pergunta de negócio | Figuras |
|---|---|---|
| [05 · Desempenho comercial](../notebooks/05_desempenho_comercial.ipynb) | Quanto do crescimento do GMV veio do volume entregue e do ticket médio? | 07 e 08 |
| [06 · Eficiência logística](../notebooks/06_eficiencia_logistica.ipynb) | Em quais meses e destinos os atrasos se concentraram? | 09 e 10 |
| [07 · Satisfação dos consumidores](../notebooks/07_satisfacao_consumidores.ipynb) | Como a frequência de notas negativas varia com o atraso e o momento da resposta? | 11 e 12 |
| [08 · Oportunidades de investimento](../notebooks/08_oportunidades_investimento.ipynb) | Onde testar melhorias e quantos atrasos a menos corresponderiam às metas simuladas? | 13 e 14 |

O notebook 08 prioriza as UFs com taxa de atraso acima da nacional e as ordena pelo número de pedidos atrasados com nota negativa. As reduções relativas de 10%, 20% e 30% são cenários aplicados ao histórico. Para estimar o efeito de uma intervenção sobre atrasos ou satisfação, é necessário avaliar o piloto.
