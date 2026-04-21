# ExperimentAnalyst Architecture

## Общая архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                     MCP Server (FastMCP)                     │
│  Предоставляет tools для внешних агентов (Claude Code и др.) │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                  LangGraph Orchestrator                      │
│              (Главный координирующий граф)                   │
└──────────────────────┬──────────────────────────────────────┘
                       │
       ┌───────────────┼───────────────┬──────────────┐
       │               │               │              │
       ▼               ▼               ▼              ▼
┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌──────────┐
│  Metrics    │ │ Comparator  │ │  Explainer  │ │  Human   │
│  Reader     │ │    Node     │ │    Node     │ │  Review  │
│  Node       │ │             │ │             │ │  Node    │
│ (no LLM)    │ │ (light LLM) │ │ (full LLM)  │ │ (HITL)   │
└─────────────┘ └─────────────┘ └─────────────┘ └──────────┘
       │               │               │              │
       └───────────────┴───────────────┴──────────────┘
                       │
                       ▼
              ┌─────────────────┐
              │  Data Sources   │
              │  - MLflow       │
              │  - File System  │
              │  - Custom       │
              └─────────────────┘
```

## Компоненты системы

### 1. MCP Server (Внешний интерфейс)

**Файл:** `src/mcp_server.py`

**Предоставляет tools:**
- `list_experiments()` - список всех экспериментов
- `get_versions(experiment_id, limit)` - получить версии эксперимента
- `compare_versions(version_ids: list)` - сравнить несколько версий
- `find_best_version(experiment_id, metric)` - найти лучшую версию по метрике
- `explain_difference(version_1, version_2)` - объяснить разницу между версиями
- `analyze_experiment(experiment_id, question)` - свободный вопрос об эксперименте
- `scan_directory(path)` - сканировать папку с результатами

**Предоставляет resources:**
- `experiments://` - список экспериментов
- `experiments://{id}/versions` - версии конкретного эксперимента
- `versions://{id}` - детали конкретной версии
- `directory://{path}` - содержимое папки с результатами

**Предоставляет prompts:**
- `analyze_results` - шаблон для анализа результатов
- `compare_models` - шаблон для сравнения моделей
- `find_best` - шаблон для поиска лучшей версии

### 2. LangGraph Orchestrator (Мозг системы)

**Файл:** `src/orchestrator.py`

**State Schema:**
```python
class AgentState(TypedDict):
    # Входные данные
    query: str                    # Вопрос пользователя
    experiment_id: Optional[str]  # ID эксперимента
    version_ids: Optional[List[str]]  # ID версий для сравнения
    source_type: str              # mlflow, filesystem, custom
    source_path: Optional[str]    # Путь к данным
    
    # Промежуточные данные
    raw_data: Optional[Dict]      # Сырые данные из источника
    metrics: Optional[Dict]       # Обработанные метрики
    comparison: Optional[Dict]    # Результат сравнения
    
    # Выходные данные
    answer: str                   # Финальный ответ
    insights: List[str]           # Инсайты
    recommendations: List[str]    # Рекомендации
    
    # Метаданные
    current_step: str             # Текущий шаг
    errors: List[str]             # Ошибки
```

**Граф:**
```
START
  │
  ▼
┌─────────────┐
│ Coordinator │ ◄─── Определяет источник данных и маршрут
└──────┬──────┘
       │
       ├─────► MetricsReader ──┐
       │       (читает данные)  │
       │                       │
       ├─────► Comparator ─────┤
       │       (сравнивает)     │
       │                       ├──► HumanReview ──► Explainer ──► END
       │                       │     (проверка)      (объясняет)
       └─────► (direct) ───────┘
```

**Логика маршрутизации:**
- Если вопрос про "лучшую версию" → MetricsReader → HumanReview → Explainer
- Если вопрос про "сравнение" → MetricsReader → Comparator → HumanReview → Explainer
- Если вопрос про "почему" → MetricsReader → HumanReview → Explainer
- Если простой запрос данных → MetricsReader → END
- HumanReview может быть пропущена (auto-approve) или обязательна (зависит от конфига)

### 3. Metrics Reader Node (Чтение данных)

**Файл:** `src/nodes/metrics_reader.py`

**Задачи:**
- Определение типа источника данных (MLflow, файловая система, custom)
- Чтение экспериментов, версий, метрик, параметров
- Парсинг различных форматов (JSON, CSV, YAML, logs)
- Фильтрация и агрегация данных
- Преобразование в унифицированный формат

**Не использует LLM** - только Python + адаптеры источников

**Поддерживаемые источники (MVP):**
- MLflow (через Python API)
- Файловая система (JSON, CSV, YAML)
- Custom (базовый интерфейс для расширений)

**Будущие расширения:**
- Weights & Biases (можно добавить позже)
- Neptune.ai (можно добавить позже)
- TensorBoard (можно добавить позже)

**Выход:**
```python
{
    "versions": [
        {
            "version_id": "v1.2.3",
            "metrics": {"accuracy": 0.95, "loss": 0.05, "f1": 0.94},
            "params": {"lr": 0.001, "batch_size": 32, "epochs": 100},
            "metadata": {
                "model": "resnet50",
                "dataset": "imagenet",
                "timestamp": "2026-04-20T10:00:00"
            },
            "artifacts": ["model.pth", "config.yaml"],
            "status": "completed"
        }
    ],
    "source_type": "mlflow",
    "source_path": "/path/to/mlruns"
}
```

### 4. Comparator Node (Сравнение)

**Файл:** `src/nodes/comparator.py`

**Задачи:**
- Сравнение метрик между версиями
- Вычисление дельт и процентных изменений
- Ранжирование по важности изменений
- Определение статистической значимости
- Выявление паттернов и трендов

**Использует легкий LLM** (например, gemini-flash, gpt-4o-mini) для:
- Определения, какие метрики важнее
- Форматирования результатов сравнения
- Выявления неочевидных паттернов

**Выход:**
```python
{
    "comparison": {
        "winner": "v1.2.3",
        "metric_deltas": {
            "accuracy": {
                "delta": +0.03,
                "percent": +3.2,
                "significance": "high",
                "trend": "improving"
            },
            "loss": {
                "delta": -0.01,
                "percent": -16.7,
                "significance": "medium",
                "trend": "improving"
            }
        },
        "param_differences": {
            "lr": {"v1": 0.001, "v2": 0.0001, "impact": "high"},
            "batch_size": {"v1": 32, "v2": 64, "impact": "medium"}
        },
        "key_insights": [
            "Меньший learning rate привел к лучшей сходимости",
            "Увеличение batch size не ухудшило результаты"
        ],
        "summary": "Версия v1.2.3 показала на 3.2% лучше accuracy при меньшем lr"
    }
}
```

### 5. Human Review Node (Human-in-the-Loop)

**Файл:** `src/nodes/human_review.py`

**Задачи:**
- Запрос подтверждения у пользователя перед финальным анализом
- Предоставление промежуточных результатов для проверки
- Возможность корректировки направления анализа
- Сбор дополнительного контекста от пользователя

**Режимы работы (конфигурируется):**

1. **Auto-approve (по умолчанию):**
   - Автоматически пропускает данные дальше
   - Используется для быстрых запросов
   - Можно включить логирование для аудита

2. **Review on threshold:**
   - Запрашивает подтверждение при неоднозначных результатах
   - Например: разница между версиями < 1%
   - Или: противоречивые метрики (accuracy вверх, f1 вниз)

3. **Always review:**
   - Всегда запрашивает подтверждение
   - Для критичных решений (выбор модели для продакшена)

**Интерфейс взаимодействия:**

```python
class HumanReviewRequest:
    summary: str              # Краткое резюме найденного
    data: Dict               # Данные для проверки
    question: str            # Вопрос пользователю
    options: List[str]       # Варианты ответа
    allow_custom: bool       # Разрешить свободный ввод
    timeout: Optional[int]   # Таймаут (авто-approve после)

class HumanReviewResponse:
    approved: bool           # Подтверждено ли
    feedback: Optional[str]  # Дополнительный контекст
    modifications: Optional[Dict]  # Корректировки данных
```

**Примеры использования:**

```python
# Пример 1: Неоднозначный результат
request = HumanReviewRequest(
    summary="Найдено 2 версии с близкими результатами",
    data={
        "v1": {"accuracy": 0.950, "f1": 0.945},
        "v2": {"accuracy": 0.951, "f1": 0.943}
    },
    question="v2 лучше по accuracy (+0.1%), но хуже по f1 (-0.2%). Какую метрику считать приоритетной?",
    options=["accuracy", "f1", "обе равны"],
    allow_custom=True
)

# Пример 2: Критичное решение
request = HumanReviewRequest(
    summary="Рекомендую версию v3 для продакшена",
    data={"version": "v3", "metrics": {...}},
    question="Подтвердить выбор v3 для деплоя?",
    options=["Да", "Нет, нужен дополнительный анализ"],
    allow_custom=False
)
```

**Интеграция с MCP:**
- MCP tool `request_human_review()` - запросить проверку
- MCP tool `get_pending_reviews()` - получить ожидающие проверки
- MCP tool `submit_review(review_id, response)` - отправить ответ

**Конфигурация (config.yaml):**
```yaml
human_review:
  mode: review_on_threshold  # auto_approve, review_on_threshold, always_review
  
  thresholds:
    metric_difference_percent: 1.0  # Запросить проверку если разница < 1%
    conflicting_metrics: true       # Запросить при противоречивых метриках
    
  timeout_seconds: 300  # Авто-approve через 5 минут
  
  notifications:
    enabled: true
    channels: ["terminal", "slack"]  # Куда отправлять уведомления
```

### 6. Explainer Node (Объяснения)

**Файл:** `src/nodes/explainer.py`

**Задачи:**
- Генерация инсайтов на основе данных
- Объяснение причин различий
- Рекомендации по улучшению
- Ответы на вопросы пользователя
- Генерация гипотез
- **Учет фидбека от Human Review**

**Использует мощный LLM** (claude-sonnet, gpt-4o) для:
- Глубокого анализа
- Генерации гипотез
- Понятных объяснений
- Контекстуальных рекомендаций

**Промпт-стратегия:**
```
Ты ML-эксперт, анализирующий результаты экспериментов.

Данные:
{raw_data}
{comparison}

Вопрос пользователя: {query}

Фидбек от пользователя (если есть): {human_feedback}

Проанализируй и объясни:
1. Что произошло (факты из данных)
2. Почему это произошло (гипотезы на основе параметров)
3. Что это значит (выводы и паттерны)
4. Что делать дальше (конкретные рекомендации)

Учитывай приоритеты пользователя из фидбека.
Будь конкретным, используй числа из данных.
```

### 7. LLM Provider (Гибкая конфигурация)

**Файл:** `src/llm_provider.py`

**Поддерживаемые провайдеры:**
```python
class LLMProvider(Enum):
    OPENROUTER = "openrouter"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    OLLAMA = "ollama"
    CUSTOM = "custom"
```

**Конфигурация (config.yaml):**
```yaml
llm:
  default_provider: openrouter
  
  providers:
    openrouter:
      api_key: ${OPENROUTER_API_KEY}
      base_url: https://openrouter.ai/api/v1
      models:
        light: google/gemini-flash-1.5
        full: anthropic/claude-3.5-sonnet
    
    openai:
      api_key: ${OPENAI_API_KEY}
      base_url: https://api.openai.com/v1
      models:
        light: gpt-4o-mini
        full: gpt-4o
    
    anthropic:
      api_key: ${ANTHROPIC_API_KEY}
      models:
        light: claude-3-haiku-20240307
        full: claude-3-5-sonnet-20241022
    
    ollama:
      base_url: http://localhost:11434
      models:
        light: qwen2.5-coder:7b
        full: qwen2.5-coder:32b

  # Какой провайдер для какой ноды
  node_assignments:
    comparator: light  # Легкая модель для сравнения
    explainer: full    # Мощная модель для объяснений
```

**Интерфейс:**
```python
class LLMClient:
    def __init__(self, config: Dict):
        self.config = config
    
    def get_model(self, node_type: str) -> ChatModel:
        """Получить модель для конкретной ноды"""
        provider = self.config["default_provider"]
        model_tier = self.config["node_assignments"][node_type]
        model_name = self.config["providers"][provider]["models"][model_tier]
        return self._create_client(provider, model_name)
    
    def _create_client(self, provider: str, model: str) -> ChatModel:
        """Создать клиент для провайдера (через LangChain)"""
        pass
```

### 8. Data Source Adapters (Адаптеры источников)

**Файл:** `src/adapters/`

**Базовый интерфейс:**
```python
class DataSourceAdapter(ABC):
    @abstractmethod
    def list_experiments(self) -> List[Experiment]:
        pass
    
    @abstractmethod
    def get_versions(self, experiment_id: str) -> List[Version]:
        pass
    
    @abstractmethod
    def get_version_details(self, version_id: str) -> VersionDetails:
        pass
    
    @abstractmethod
    def search_versions(self, filters: Dict) -> List[Version]:
        pass
```

**Реализации (MVP):**
- `MLflowAdapter` - для MLflow tracking server
- `FileSystemAdapter` - для папок с результатами (JSON, CSV, YAML)
- `CustomAdapter` - базовый класс для кастомных источников

**Будущие адаптеры:**
- `WandBAdapter` - для Weights & Biases (пользователи могут экспортировать в файлы)
- `NeptuneAdapter` - для Neptune.ai (пользователи могут экспортировать в файлы)
- `TensorBoardAdapter` - для TensorBoard логов

## Discovery & Configuration (Как система находит данные)

### Проблема
Система должна автоматически понять:
1. Где искать данные (папка, MLflow URI, API endpoint)
2. Какой формат данных (JSON, CSV, MLflow, custom)
3. Какая структура (где метрики, параметры, версии)

### Решение: Многоуровневая стратегия

#### Уровень 1: Явная конфигурация (config.yaml)

```yaml
data_sources:
  # Дефолтный источник
  default: local_experiments
  
  # Список источников
  sources:
    local_experiments:
      type: filesystem
      path: ./experiments
      structure: auto  # auto-detect или explicit
      
    mlflow_tracking:
      type: mlflow
      tracking_uri: http://localhost:5000
      
    wandb_project:
      type: wandb
      project: my-project
      entity: my-team
      api_key: ${WANDB_API_KEY}

# Автоматическое определение структуры
auto_discovery:
  enabled: true
  scan_depth: 3  # Глубина сканирования папок
  
  # Паттерны для поиска файлов с метриками
  metric_files:
    - "**/metrics.json"
    - "**/results.json"
    - "**/eval_results.json"
    - "**/metrics.yaml"
    - "**/metrics.csv"
  
  # Паттерны для поиска файлов с параметрами
  param_files:
    - "**/params.json"
    - "**/config.yaml"
    - "**/hparams.json"
  
  # Паттерны для определения версий
  version_patterns:
    - "v{major}.{minor}.{patch}"  # v1.2.3
    - "version_{number}"           # version_1
    - "run_{timestamp}"            # run_20260420
    - "{name}_{date}"              # model_2026-04-20
```

#### Уровень 2: Автоматическое определение (Auto-discovery)

**Алгоритм:**

```python
class DataSourceDiscovery:
    def discover(self, path: str) -> DataSourceConfig:
        """Автоматически определить структуру данных"""
        
        # 1. Проверить, это MLflow?
        if self._is_mlflow(path):
            return self._configure_mlflow(path)
        
        # 2. Проверить, это W&B?
        if self._is_wandb(path):
            return self._configure_wandb(path)
        
        # 3. Файловая система - сканировать структуру
        return self._discover_filesystem(path)
    
    def _discover_filesystem(self, path: str) -> FileSystemConfig:
        """Определить структуру файловой системы"""
        
        # Шаг 1: Найти все файлы с метриками
        metric_files = self._find_files(path, self.config.metric_files)
        
        # Шаг 2: Определить структуру версий
        version_structure = self._infer_version_structure(metric_files)
        
        # Шаг 3: Определить формат файлов
        file_format = self._detect_format(metric_files[0])
        
        # Шаг 4: Определить схему данных
        schema = self._infer_schema(metric_files[0])
        
        return FileSystemConfig(
            path=path,
            version_structure=version_structure,
            file_format=file_format,
            schema=schema
        )
    
    def _infer_version_structure(self, files: List[Path]) -> VersionStructure:
        """Определить, как организованы версии"""
        
        # Вариант 1: Папки с версиями
        # experiments/
        #   v1/metrics.json
        #   v2/metrics.json
        if self._is_folder_based(files):
            return VersionStructure(
                type="folder",
                pattern=self._extract_folder_pattern(files)
            )
        
        # Вариант 2: Файлы с версиями в имени
        # experiments/
        #   metrics_v1.json
        #   metrics_v2.json
        if self._is_filename_based(files):
            return VersionStructure(
                type="filename",
                pattern=self._extract_filename_pattern(files)
            )
        
        # Вариант 3: Один файл со всеми версиями
        # experiments/all_results.json
        # {"v1": {...}, "v2": {...}}
        if self._is_single_file(files):
            return VersionStructure(
                type="single_file",
                version_key=self._find_version_key(files[0])
            )
    
    def _infer_schema(self, file: Path) -> DataSchema:
        """Определить схему данных в файле"""
        
        data = self._load_file(file)
        
        # Найти поля с метриками (числовые значения)
        metrics = self._find_numeric_fields(data)
        
        # Найти поля с параметрами
        params = self._find_param_fields(data)
        
        # Найти метаданные
        metadata = self._find_metadata_fields(data)
        
        return DataSchema(
            metrics=metrics,
            params=params,
            metadata=metadata
        )
```

#### Уровень 3: Интерактивное определение (с помощью LLM)

Если автоматическое определение не уверено (confidence < 0.8), используем LLM:

```python
class LLMBasedDiscovery:
    def discover_with_llm(self, path: str, sample_files: List[Path]) -> DataSourceConfig:
        """Использовать LLM для определения структуры"""
        
        # Прочитать примеры файлов
        samples = [self._read_sample(f) for f in sample_files[:3]]
        
        prompt = f"""
        Проанализируй структуру данных экспериментов:
        
        Путь: {path}
        
        Примеры файлов:
        {samples}
        
        Определи:
        1. Как организованы версии? (папки/файлы/один файл)
        2. Где находятся метрики? (путь в JSON/колонки в CSV)
        3. Где находятся параметры?
        4. Как идентифицировать версии?
        
        Верни JSON конфигурацию.
        """
        
        config = self.llm.invoke(prompt)
        return self._parse_llm_config(config)
```

#### Уровень 4: Пользовательское уточнение (Human-in-the-Loop)

Если LLM не уверен, спросить пользователя:

```python
class InteractiveDiscovery:
    def discover_interactive(self, path: str) -> DataSourceConfig:
        """Интерактивное определение с пользователем"""
        
        # Показать найденные файлы
        files = self._scan_directory(path)
        
        # Спросить пользователя
        response = self.ask_user(
            question="Найдено несколько типов файлов. Какие содержат метрики?",
            options=[
                f"metrics.json ({len([f for f in files if 'metrics.json' in f.name])} файлов)",
                f"results.json ({len([f for f in files if 'results.json' in f.name])} файлов)",
                "Другое (укажу вручную)"
            ]
        )
        
        # Показать пример файла
        sample = self._read_sample(files[0])
        
        response = self.ask_user(
            question=f"Пример содержимого:\n{sample}\n\nГде находятся метрики?",
            options=[
                "В корне файла",
                "В поле 'metrics'",
                "В поле 'results'",
                "Другое (укажу путь)"
            ]
        )
        
        return self._build_config_from_responses(responses)
```

### Примеры структур данных

#### Структура 1: Папки с версиями (MLflow-style)

```
experiments/
├── experiment_1/
│   ├── run_abc123/
│   │   ├── metrics/
│   │   │   ├── accuracy
│   │   │   └── loss
│   │   ├── params/
│   │   │   ├── lr
│   │   │   └── batch_size
│   │   └── meta.yaml
│   └── run_def456/
│       └── ...
```

**Конфигурация:**
```yaml
structure:
  type: mlflow
  experiment_path: "{root}/{experiment_id}"
  run_path: "{experiment_path}/{run_id}"
  metrics_path: "{run_path}/metrics"
  params_path: "{run_path}/params"
```

#### Структура 2: JSON файлы с версиями

```
experiments/
├── v1/
│   ├── metrics.json      # {"accuracy": 0.92, "loss": 0.05}
│   └── config.json       # {"lr": 0.001, "batch_size": 32}
├── v2/
│   ├── metrics.json
│   └── config.json
```

**Конфигурация:**
```yaml
structure:
  type: folder_based
  version_pattern: "v{number}"
  metrics_file: "metrics.json"
  params_file: "config.json"
  schema:
    metrics: "."  # В корне файла
    params: "."
```

#### Структура 3: Один файл со всеми результатами

```
experiments/
└── all_results.json
```

```json
{
  "experiments": [
    {
      "version": "v1",
      "metrics": {"accuracy": 0.92},
      "params": {"lr": 0.001},
      "timestamp": "2026-04-20T10:00:00"
    },
    {
      "version": "v2",
      "metrics": {"accuracy": 0.95},
      "params": {"lr": 0.0001},
      "timestamp": "2026-04-21T10:00:00"
    }
  ]
}
```

**Конфигурация:**
```yaml
structure:
  type: single_file
  file: "all_results.json"
  schema:
    experiments_list: "experiments"
    version_field: "version"
    metrics_field: "metrics"
    params_field: "params"
```

#### Структура 4: CSV файлы

```
experiments/
└── results.csv
```

```csv
version,accuracy,loss,lr,batch_size,timestamp
v1,0.92,0.05,0.001,32,2026-04-20T10:00:00
v2,0.95,0.03,0.0001,64,2026-04-21T10:00:00
```

**Конфигурация:**
```yaml
structure:
  type: csv
  file: "results.csv"
  schema:
    version_column: "version"
    metric_columns: ["accuracy", "loss"]
    param_columns: ["lr", "batch_size"]
    metadata_columns: ["timestamp"]
```

### Полный поток Discovery

```
1. Пользователь запрашивает: "Какая версия лучше в ./experiments?"
   ↓
2. Coordinator проверяет кэш конфигураций
   ↓
3. Если нет в кэше → DataSourceDiscovery.discover("./experiments")
   ↓
4. Auto-discovery:
   - Сканирует папку
   - Находит: v1/metrics.json, v2/metrics.json
   - Определяет: folder_based структура
   - Читает пример: {"accuracy": 0.92, "loss": 0.05}
   - Определяет схему: metrics в корне
   - Confidence: 0.95 ✓
   ↓
5. Сохраняет конфигурацию в кэш (.experiment_analyst/config.json)
   ↓
6. MetricsReader использует конфигурацию для чтения данных
   ↓
7. Возвращает унифицированный формат
```

### Кэширование конфигураций

```
.experiment_analyst/
├── discovered_sources.json  # Кэш найденных источников
└── schemas/
    ├── experiments_hash1.json
    └── experiments_hash2.json
```

```json
{
  "path": "./experiments",
  "discovered_at": "2026-04-21T10:00:00",
  "confidence": 0.95,
  "structure": {
    "type": "folder_based",
    "version_pattern": "v{number}",
    "metrics_file": "metrics.json",
    "schema": {...}
  }
}
```

## Структура проекта

```
ExperimentAnalyst/
├── src/
│   ├── __init__.py
│   ├── mcp_server.py           # FastMCP сервер
│   ├── orchestrator.py         # LangGraph граф
│   ├── llm_provider.py         # Провайдер LLM
│   ├── discovery.py            # Auto-discovery источников данных
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── metrics_reader.py   # Нода чтения метрик
│   │   ├── comparator.py       # Нода сравнения
│   │   ├── explainer.py        # Нода объяснений
│   │   └── human_review.py     # Нода human-in-the-loop
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── base.py             # Базовый адаптер
│   │   ├── mlflow_adapter.py   # MLflow адаптер
│   │   ├── filesystem_adapter.py # Файловая система
│   │   └── custom_adapter.py   # Кастомные источники
│   └── utils/
│       ├── __init__.py
│       ├── config.py           # Загрузка конфигурации
│       ├── prompts.py          # Промпт-шаблоны
│       └── parsers.py          # Парсеры форматов
├── config/
│   ├── config.yaml             # Основная конфигурация
│   └── config.example.yaml     # Пример конфигурации
├── .experiment_analyst/        # Кэш и автоматически созданные конфиги
│   ├── discovered_sources.json
│   └── schemas/
├── tests/
│   ├── test_nodes.py
│   ├── test_orchestrator.py
│   ├── test_adapters.py
│   ├── test_discovery.py
│   └── test_mcp_server.py
├── examples/
│   ├── basic_usage.py          # Примеры использования
│   ├── mcp_client_example.py   # Пример MCP клиента
│   └── custom_adapter_example.py # Пример кастомного адаптера
├── pyproject.toml              # Poetry dependencies
├── README.md
├── ARCHITECTURE.md             # Этот файл
└── .env.example                # Пример переменных окружения
```

## Поток данных (пример)

**Запрос:** "Какая версия модели лучше в папке ./experiments/resnet?"

```
1. MCP Server получает запрос
   ↓
2. Orchestrator создает state:
   {
     "query": "Какая версия модели лучше?",
     "source_type": "filesystem",
     "source_path": "./experiments/resnet"
   }
   ↓
3. Coordinator определяет маршрут:
   MetricsReader → Comparator → Explainer
   ↓
4. MetricsReader (FileSystemAdapter):
   - Сканирует папку ./experiments/resnet
   - Находит файлы: v1/metrics.json, v2/metrics.json, v3/metrics.json
   - Парсит метрики из каждого файла
   {
     "versions": [
       {"version_id": "v1", "metrics": {"accuracy": 0.92}},
       {"version_id": "v2", "metrics": {"accuracy": 0.95}},
       {"version_id": "v3", "metrics": {"accuracy": 0.94}}
     ]
   }
   ↓
5. Comparator анализирует (light LLM):
   {
     "comparison": {
       "winner": "v2",
       "ranking": ["v2", "v3", "v1"],
       "key_differences": ["v2 на 3% лучше v1", "v3 хуже v2 на 1%"]
     }
   }
   ↓
6. Explainer генерирует ответ (full LLM):
   "Лучшая версия - v2 с accuracy 0.95 (+3% к v1).
    Версия v3 показала регрессию на 1%, возможно из-за 
    переобучения. Рекомендую использовать v2 для продакшена."
   ↓
7. MCP Server возвращает результат
```

## Преимущества архитектуры

1. **Универсальность:** Работает с любыми источниками данных (MLflow, файлы, API)
2. **Модульность:** Каждая нода независима, легко тестировать
3. **Гибкость LLM:** Можно менять провайдера за 2 секунды в config.yaml
4. **Эффективность:** Легкие модели для простых задач, мощные для сложных
5. **Расширяемость:** Легко добавить новые ноды или адаптеры
6. **MCP интеграция:** Можно использовать из любого MCP-клиента
7. **Переиспользование:** Можно использовать ноды отдельно от MCP

## Расширения (будущее)

### Дополнительные ноды:
- **Recommender Node** - рекомендации по следующим экспериментам
- **Visualizer Node** - генерация графиков и визуализаций
- **Anomaly Detector Node** - поиск аномалий в результатах
- **Trend Analyzer Node** - анализ трендов во времени

### Дополнительные адаптеры (по запросу):
- Weights & Biases
- Neptune.ai
- TensorBoard
- Sacred
- Comet.ml
- Kubeflow Pipelines
- Custom REST API

### Дополнительные фичи:
- Автоматические отчеты
- Slack/Email уведомления
- Интеграция с CI/CD
- Web UI для визуализации
- Экспорт в различные форматы

## Следующие шаги

1. ✅ Создать архитектуру
2. Создать структуру проекта
3. Реализовать базовые адаптеры (MLflow, FileSystem)
4. Реализовать LLM provider с конфигурацией
5. Реализовать ноды (MetricsReader → Comparator → Explainer)
6. Собрать LangGraph граф
7. Обернуть в FastMCP сервер
8. Написать тесты и примеры
9. Документация и README
