# ExperimentAnalyst - Структура проекта

```
ExperimentAnalyst/
│
├── src/
│   ├── experiment_analyst/
│   │   ├── __init__.py
│   │   │
│   │   ├── mcp_server.py              # FastMCP сервер (точка входа для MCP)
│   │   │   └── Экспортирует tools, resources, prompts
│   │   │
│   │   ├── orchestrator.py            # LangGraph граф (главный оркестратор)
│   │   │   ├── AgentState (TypedDict)
│   │   │   ├── create_graph() -> StateGraph
│   │   │   └── Coordinator node
│   │   │
│   │   ├── llm_provider.py            # Провайдер LLM (гибкая конфигурация)
│   │   │   ├── LLMProvider (Enum)
│   │   │   ├── LLMClient
│   │   │   └── get_model(node_type) -> ChatModel
│   │   │
│   │   ├── discovery.py               # Auto-discovery источников данных
│   │   │   ├── DataSourceDiscovery
│   │   │   ├── discover(path) -> DataSourceConfig
│   │   │   ├── _discover_filesystem()
│   │   │   ├── _infer_version_structure()
│   │   │   └── _infer_schema()
│   │   │
│   │   ├── nodes/                     # Ноды LangGraph
│   │   │   ├── __init__.py
│   │   │   │
│   │   │   ├── metrics_reader.py      # Чтение метрик (без LLM)
│   │   │   │   ├── MetricsReaderNode
│   │   │   │   └── read_metrics(state) -> state
│   │   │   │
│   │   │   ├── comparator.py          # Сравнение версий (light LLM)
│   │   │   │   ├── ComparatorNode
│   │   │   │   └── compare_versions(state) -> state
│   │   │   │
│   │   │   ├── human_review.py        # Human-in-the-loop
│   │   │   │   ├── HumanReviewNode
│   │   │   │   ├── HumanReviewRequest
│   │   │   │   ├── HumanReviewResponse
│   │   │   │   └── request_review(state) -> state
│   │   │   │
│   │   │   └── explainer.py           # Генерация инсайтов (full LLM)
│   │   │       ├── ExplainerNode
│   │   │       └── explain(state) -> state
│   │   │
│   │   ├── adapters/                  # Адаптеры источников данных
│   │   │   ├── __init__.py
│   │   │   │
│   │   │   ├── base.py                # Базовый интерфейс
│   │   │   │   ├── DataSourceAdapter (ABC)
│   │   │   │   ├── Experiment (dataclass)
│   │   │   │   ├── Version (dataclass)
│   │   │   │   └── VersionDetails (dataclass)
│   │   │   │
│   │   │   ├── mlflow_adapter.py      # MLflow tracking server
│   │   │   │   ├── MLflowAdapter
│   │   │   │   ├── list_experiments()
│   │   │   │   ├── get_versions()
│   │   │   │   └── get_version_details()
│   │   │   │
│   │   │   ├── filesystem_adapter.py  # Файловая система
│   │   │   │   ├── FileSystemAdapter
│   │   │   │   ├── _scan_directory()
│   │   │   │   ├── _parse_json()
│   │   │   │   ├── _parse_csv()
│   │   │   │   └── _parse_yaml()
│   │   │   │
│   │   │   └── custom_adapter.py      # Базовый класс для кастомных
│   │   │       └── CustomAdapter (ABC)
│   │   │
│   │   └── utils/                     # Утилиты
│   │       ├── __init__.py
│   │       │
│   │       ├── config.py              # Загрузка конфигурации
│   │       │   ├── load_config() -> Dict
│   │       │   ├── get_llm_config()
│   │       │   └── get_data_source_config()
│   │       │
│   │       ├── prompts.py             # Промпт-шаблоны
│   │       │   ├── COMPARATOR_PROMPT
│   │       │   ├── EXPLAINER_PROMPT
│   │       │   └── format_prompt()
│   │       │
│   │       └── parsers.py             # Парсеры форматов
│   │           ├── parse_json()
│   │           ├── parse_csv()
│   │           ├── parse_yaml()
│   │           └── detect_format()
│
├── config/                            # Конфигурационные файлы
│   ├── config.yaml                    # Основная конфигурация
│   │   ├── llm: (провайдеры, модели)
│   │   ├── data_sources: (источники данных)
│   │   ├── auto_discovery: (настройки auto-discovery)
│   │   └── human_review: (настройки HITL)
│   │
│   └── config.example.yaml            # Пример конфигурации (для документации)
│
├── .experiment_analyst/               # Кэш и автоматически созданные конфиги
│   ├── discovered_sources.json        # Кэш найденных источников
│   └── schemas/                       # Схемы данных
│       ├── source_hash1.json
│       └── source_hash2.json
│
├── tests/                             # Тесты
│   ├── __init__.py
│   │
│   ├── test_nodes.py                  # Тесты нод
│   │   ├── test_metrics_reader()
│   │   ├── test_comparator()
│   │   ├── test_human_review()
│   │   └── test_explainer()
│   │
│   ├── test_orchestrator.py           # Тесты графа
│   │   ├── test_graph_creation()
│   │   ├── test_routing()
│   │   └── test_full_flow()
│   │
│   ├── test_adapters.py               # Тесты адаптеров
│   │   ├── test_mlflow_adapter()
│   │   ├── test_filesystem_adapter()
│   │   └── test_custom_adapter()
│   │
│   ├── test_discovery.py              # Тесты auto-discovery
│   │   ├── test_discover_mlflow()
│   │   ├── test_discover_filesystem()
│   │   └── test_infer_schema()
│   │
│   ├── test_mcp_server.py             # Тесты MCP сервера
│   │   ├── test_tools()
│   │   ├── test_resources()
│   │   └── test_prompts()
│   │
│   └── fixtures/                      # Тестовые данные
│       ├── sample_mlflow/
│       ├── sample_filesystem/
│       └── sample_configs/
│
├── examples/                          # Примеры использования
│   ├── basic_usage.py                 # Базовое использование
│   │   └── Пример: найти лучшую версию
│   │
│   ├── mcp_client_example.py          # Пример MCP клиента
│   │   └── Как использовать через MCP
│   │
│   ├── custom_adapter_example.py      # Пример кастомного адаптера
│   │   └── Как создать свой адаптер
│   │
│   └── human_review_example.py        # Пример с human-in-the-loop
│       └── Как работает HITL
│
├── docs/                              # Документация
│   ├── getting_started.md             # Быстрый старт
│   ├── configuration.md               # Настройка конфигурации
│   ├── adapters.md                    # Работа с адаптерами
│   ├── mcp_integration.md             # Интеграция с MCP
│   └── custom_adapters.md             # Создание кастомных адаптеров
│
├── pyproject.toml                     # Poetry dependencies
│   ├── [tool.poetry]
│   ├── [tool.poetry.dependencies]
│   │   ├── python = "^3.10"
│   │   ├── langchain = "^0.1.0"
│   │   ├── langgraph = "^0.0.20"
│   │   ├── fastmcp = "^0.1.0"
│   │   ├── mlflow = "^2.10.0"
│   │   ├── pydantic = "^2.0.0"
│   │   ├── pyyaml = "^6.0"
│   │   ├── pandas = "^2.0.0"
│   │   └── openai = "^1.0.0"  # Для OpenRouter/OpenAI
│   │
│   └── [tool.poetry.dev-dependencies]
│       ├── pytest = "^7.0.0"
│       ├── pytest-asyncio = "^0.21.0"
│       └── black = "^23.0.0"
│
├── README.md                          # Основная документация
│   ├── Описание проекта
│   ├── Установка
│   ├── Быстрый старт
│   ├── Примеры использования
│   └── Архитектура (ссылка на ARCHITECTURE.md)
│
├── ARCHITECTURE.md                    # Детальная архитектура (уже создан)
│
├── .env.example                       # Пример переменных окружения
│   ├── OPENROUTER_API_KEY=
│   ├── OPENAI_API_KEY=
│   ├── ANTHROPIC_API_KEY=
│   └── MLFLOW_TRACKING_URI=
│
├── .gitignore                         # Git ignore
│   ├── .venv/
│   ├── __pycache__/
│   ├── .experiment_analyst/
│   ├── .env
│   └── *.pyc
│
└── LICENSE                            # Лицензия (MIT)
```

## Размер файлов (примерная оценка)

### Основные модули:
- `mcp_server.py` - ~200 строк (tools, resources, prompts)
- `orchestrator.py` - ~300 строк (граф, state, coordinator)
- `llm_provider.py` - ~150 строк (провайдеры, конфигурация)
- `discovery.py` - ~400 строк (auto-discovery, inference)

### Ноды:
- `metrics_reader.py` - ~200 строк
- `comparator.py` - ~150 строк
- `human_review.py` - ~200 строк
- `explainer.py` - ~150 строк

### Адаптеры:
- `base.py` - ~100 строк (интерфейсы, dataclasses)
- `mlflow_adapter.py` - ~250 строк
- `filesystem_adapter.py` - ~300 строк
- `custom_adapter.py` - ~50 строк

### Утилиты:
- `config.py` - ~100 строк
- `prompts.py` - ~150 строк
- `parsers.py` - ~200 строк

**Итого: ~2,500-3,000 строк кода (без тестов)**

## Ключевые зависимости

```toml
[tool.poetry.dependencies]
python = "^3.10"
langchain = "^0.1.0"           # Для LLM интеграции
langgraph = "^0.0.20"          # Для графа
fastmcp = "^0.1.0"             # Для MCP сервера
mlflow = "^2.10.0"             # Для MLflow адаптера
pydantic = "^2.0.0"            # Для валидации данных
pyyaml = "^6.0"                # Для YAML конфигов
pandas = "^2.0.0"              # Для работы с CSV
openai = "^1.0.0"              # Для OpenRouter/OpenAI
anthropic = "^0.18.0"          # Опционально для Anthropic
```

## Порядок создания

1. **Базовая структура** (1 день)
   - pyproject.toml
   - config.yaml
   - Базовые __init__.py

2. **Утилиты** (1 день)
   - config.py
   - parsers.py
   - prompts.py

3. **LLM Provider** (1 день)
   - llm_provider.py
   - Поддержка OpenRouter, OpenAI, Anthropic, Ollama

4. **Адаптеры** (2-3 дня)
   - base.py
   - filesystem_adapter.py (приоритет)
   - mlflow_adapter.py

5. **Discovery** (2 дня)
   - discovery.py
   - Auto-detection структуры

6. **Ноды** (3-4 дня)
   - metrics_reader.py
   - comparator.py
   - human_review.py
   - explainer.py

7. **Orchestrator** (2 дня)
   - orchestrator.py
   - LangGraph граф
   - Routing logic

8. **MCP Server** (1-2 дня)
   - mcp_server.py
   - Tools, resources, prompts

9. **Тесты** (2-3 дня)
   - Юнит-тесты для всех модулей
   - Интеграционные тесты

10. **Документация и примеры** (1-2 дня)
    - README.md
    - Примеры использования

**Итого: 2-3 недели на полную реализацию MVP**

Готов начинать создавать файлы?
