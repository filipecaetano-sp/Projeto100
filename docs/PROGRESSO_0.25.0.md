# Projeto 100 — 0.25.0

Atualização incremental sobre 0.24.0. Sem alteração do identificador, esquema Room ou mecanismo de assinatura. Os registros reais não são modificados pela atualização. O pipeline existente continua montando o código fonte a partir do ZIP-base.

## Motor
- Perda positiva, dias civis reais, precisão Double, arredondamento apenas de exibição.
- Média histórica desde a referência original; períodos observados de 7, 14, 21, 28, 42 e 90 dias, sem preencher lacunas; estimativa robusta Theil–Sen existente.
- Média necessária linear: (peso − objetivo) × 7 / dias restantes. Referência da próxima pesagem sem recuperar o desvio original; não é prescrição.
- Confirmação de variação incomum separada do alerta de perda rápida; cenários estatísticos do modelo anterior, com calibração retrospectiva e sem alegar probabilidade.
- Comparação explícita com planejamento original. Segurança separada da situação de ritmo.
- Meses estritamente de calendário; grupos de barras com escala comum; filtro até a meta inclui prazo mesmo sem projeção.

## Validação
Testes de regressão anteriores preservados e caso de 14/12/2026 adicionado ao SelfTest. O GitHub Actions executa build, testes e emulador antes de publicar. Não interpretar este texto como confirmação de execução bem-sucedida.

## Limitações
O perfil e metas oficiais mantêm as definições existentes; não há nova migração ou armazenamento independente de previsões emitidas. Ainda não há calendário de metas adaptativas persistidas, novos formatos CSV/JSON, gestão completa de conquistas ou auditoria visual em aparelho físico. A previsão usa cenários condicionais, não intervalos de probabilidade calibrados. O app não mede gordura, gasto energético, ingestão ou recuperação. Notificações dependem das restrições do Android. Atualização sem perda exige assinatura compatível; exporte backup antes de instalar se houver dúvida.
