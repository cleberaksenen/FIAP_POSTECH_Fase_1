# Arquitetura de dados do projeto Olist

FIAP · Pós-Tech · Tech Challenge da Fase 1

O projeto usa a arquitetura Medalhão em diretórios locais. A camada **Bronze** preserva os CSVs da Olist. A **Silver** reunirá tabelas tratadas e a **Gold** fornecerá indicadores para o relatório executivo destinado a investidores e acionistas.

A aquisição e a conferência da Bronze foram executadas com a versão 2 do [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). As pastas Silver e Gold já existem. As transformações e os indicadores dessas camadas estão em planejamento.

## Fluxo dos dados

As setas contínuas indicam etapas executadas. As setas tracejadas indicam etapas previstas.

```mermaid
flowchart TD
    A["Olist no Kaggle · versão 2"] --> B["Aquisição com KaggleHub"]
    B --> C["Bronze · CSV originais"]
    C --> D["Conferir inventário e SHA-256"]
    B --> E["Cache da versão 2"]
    E --> D
    D -.-> F["Diagnosticar qualidade e relacionamentos"]
    F -.-> G["Tratar dados e registrar alterações"]
    G -.-> H["Silver · Parquet"]
    H -.-> I["Explorar os dados"]
    I -.-> J["Definir e validar indicadores"]
    H -.-> J
    J -.-> K["Gold · Parquet"]
    K -.-> L["Relatório e apresentação executiva"]
```

## Responsabilidades e critérios de validação

| Camada | Armazenamento | Responsabilidade | Critério de validação |
|---|---|---|---|
| Bronze | `data/bronze/` · CSV | Preservar o conteúdo da fonte, sem edição manual | Conferir nomes, arquivos vazios e correspondência dos hashes com o cache da versão 2 |
| Silver | `data/silver/` · Parquet com Snappy | Padronizar tipos e tratar inconsistências com regras documentadas | Conferir chaves, ausências, duplicidades e datas. Explicar mudanças nas contagens por tabela |
| Gold | `data/gold/` · Parquet com Snappy | Consolidar métricas na unidade de análise de cada pergunta de negócio | Documentar fórmulas, filtros e denominadores. Reconciliar totais com a Silver |

Os caminhos, formatos, nomes esperados e a versão da fonte estão em [src/config.py](../src/config.py). O Git versiona código, documentação e arquivos `.gitkeep`. Os dados permanecem nas pastas locais.

## Como reproduzir a Bronze

Na raiz do repositório, com o ambiente Python 3.12 do projeto ativo, execute os comandos na ordem indicada.

```shell
python -m pip install -r requirements.txt
python -m pip check
python -m src.config
python -m src.download_data
```

Em seguida, selecione o mesmo ambiente como kernel do Jupyter. Reinicie o kernel de cada notebook e execute todas as células na ordem abaixo.

1. [Validação do ambiente](../notebooks/00_validacao_ambiente.ipynb) confere as versões, testa as importações e verifica os diretórios.
2. [Aquisição dos dados](../notebooks/01_aquisicao_dados.ipynb) executa a aquisição, compara os hashes e apresenta as dimensões e os atributos das tabelas.

### Como interpretar os controles

O [módulo de aquisição](../src/download_data.py) solicita `olistbr/brazilian-ecommerce/versions/2` ao KaggleHub, que pode reutilizar a cópia em cache. O módulo confere os CSVs de origem e copia os ausentes para a Bronze. Se um arquivo local já existe e tem tamanho diferente da referência, a execução é interrompida. Arquivos de mesmo tamanho são preservados.

O notebook de aquisição detecta CSVs locais inesperados e compara o SHA-256 de cada arquivo com a referência em cache. Essa comparação também detecta alterações que preservam o tamanho do arquivo. A correspondência confirma a fidelidade da cópia local à referência usada. A qualidade dos registros e a validade dos relacionamentos exigem testes próprios.

Se houver divergência, interrompa o processamento antes da Silver. Confira a versão solicitada, identifique o arquivo indicado e preserve a cópia divergente fora da Bronze para investigação. Após verificar a referência, execute a aquisição novamente e repita a comparação dos hashes.

## Referência observada na versão 2

| Tabela | Registros | Colunas |
|---|---:|---:|
| geolocation | 1.000.163 | 5 |
| order_items | 112.650 | 7 |
| order_payments | 103.886 | 5 |
| customers | 99.441 | 5 |
| orders | 99.441 | 8 |
| order_reviews | 99.224 | 7 |
| products | 32.951 | 9 |
| sellers | 3.095 | 4 |
| product_category_name_translation | 71 | 2 |
| **Total** | **1.550.922** | **52** |

Os nove CSVs ocupam **126.186.995 bytes** (126,19 MB). Todos continham registros e os nove hashes coincidiram com a referência. Os 52 campos representam 45 nomes distintos. Cinco nomes aparecem em mais de uma tabela.

O total de linhas soma entidades diferentes. A tabela `orders` contém 99.441 linhas. A contagem de pedidos únicos depende da validação de `order_id`.

## Decisões para as próximas camadas

### Silver

- Ler os prefixos de CEP como texto e verificar o comprimento antes de padronizar. Avaliar quantas coordenadas existem por prefixo antes de associar geolocalização a clientes ou vendedores.
- Validar os oito campos temporais, registrando falhas de conversão e verificando a sequência dos eventos conforme o status do pedido.
- Testar a unicidade das chaves candidatas e medir os registros sem correspondência. Documentar exceções e comparar as contagens antes e depois de cada tratamento.

### Gold

- Para métricas por pedido, agregar itens e pagamentos separadamente por `order_id` antes de cruzá-los. Um pedido com dois itens e três pagamentos produziria seis linhas em uma junção direta e poderia inflar os valores.
- Para analisar recompra, verificar a relação entre `customer_id` e `customer_unique_id` e definir o período de observação por cliente.
- Distinguir valor dos produtos, frete e pagamentos. As tabelas inventariadas não informam comissões e custos operacionais suficientes para estimar diretamente a receita líquida ou o lucro da Olist.
