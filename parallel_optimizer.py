import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, as_completed
import pickle
import hashlib
from functools import lru_cache
import time
from itertools import combinations_with_replacement
from collections import defaultdict

# Проверяем доступность OptimizedArtifactOptimizer
try:
    from optimized_algorithm import OptimizedArtifactOptimizer
    OPTIMIZED_ALGORITHM_AVAILABLE = True
except ImportError:
    OPTIMIZED_ALGORITHM_AVAILABLE = False
    print("OptimizedArtifactOptimizer недоступен, будет использована заглушка")
    # Создаем заглушку
    class OptimizedArtifactOptimizer:
        def __init__(self):
            pass
        def optimize_with_branch_and_bound(self, *args, **kwargs):
            return []

class ParallelArtifactOptimizer:
    def __init__(self, num_processes=None):
        self.num_processes = num_processes or mp.cpu_count()
        self.cache_file = "optimization_cache.pkl"
        self.cache = self.load_cache()
        
    def load_cache(self):
        """Загружает кэш из файла"""
        try:
            with open(self.cache_file, 'rb') as f:
                return pickle.load(f)
        except:
            return {}
    
    def save_cache(self):
        """Сохраняет кэш в файл"""
        with open(self.cache_file, 'wb') as f:
            pickle.dump(self.cache, f)
    
    def get_cache_key(self, artifacts, required_buffs, max_slots, min_quality, max_quality):
        """Создает ключ кэша для комбинации параметров"""
        # Создаем хеш из параметров
        params_str = f"{len(artifacts)}_{required_buffs}_{max_slots}_{min_quality}_{max_quality}"
        return hashlib.md5(params_str.encode()).hexdigest()
    
    @lru_cache(maxsize=10000)
    def calculate_buffs_cached(self, artifact_name, quality, potential):
        """Кэшированное вычисление баффов артефакта"""
        # Здесь должна быть логика вычисления баффов
        # Пока возвращаем заглушку
        return {"dummy_buff": quality * potential / 100}
    
    def process_combination_chunk(self, chunk_data):
        """Обрабатывает чанк комбинаций в отдельном процессе"""
        combinations, required_buffs, min_quality, max_quality = chunk_data
        results = []
        
        for combo in combinations:
            # Оцениваем комбинацию
            score = self.evaluate_combination_parallel(combo, required_buffs, min_quality, max_quality)
            if score > -1000:  # Фильтруем очень плохие комбинации
                results.append((combo, score))
        
        return results
    
    def evaluate_combination_parallel(self, combo, required_buffs, min_quality, max_quality):
        """Оценивает комбинацию артефактов (для параллельной обработки)"""
        total_buffs = defaultdict(float)
        
        for art in combo:
            # Используем кэшированные вычисления
            buffs = self.calculate_buffs_cached(art.name, max_quality, 15)
            for buff, value in buffs.items():
                total_buffs[buff] += value
        
        # Проверяем соответствие требованиям
        score = 0
        for buff, required in required_buffs.items():
            if buff in total_buffs:
                if required == '*':
                    score += total_buffs[buff]
                elif isinstance(required, str) and required.startswith('>'):
                    need = float(required[1:])
                    if total_buffs[buff] >= need:
                        score += total_buffs[buff]
                    else:
                        score -= (need - total_buffs[buff]) * 10
                else:
                    try:
                        target = float(required)
                        deviation = abs(total_buffs[buff] - target)
                        score -= deviation
                    except:
                        score -= 100
            else:
                score -= 100
        
        return score
    
    def parallel_optimize(self, artifacts, required_buffs, max_slots, min_quality, max_quality):
        """Параллельная оптимизация комбинаций"""
        
        # Проверяем кэш
        cache_key = self.get_cache_key(artifacts, required_buffs, max_slots, min_quality, max_quality)
        if cache_key in self.cache:
            print("Используем кэшированный результат")
            return self.cache[cache_key]
        
        # Генерируем все комбинации
        all_combinations = list(combinations_with_replacement(artifacts, max_slots))
        
        # Разбиваем на чанки для параллельной обработки
        chunk_size = max(1, len(all_combinations) // self.num_processes)
        chunks = []
        
        for i in range(0, len(all_combinations), chunk_size):
            chunk = all_combinations[i:i + chunk_size]
            chunks.append((chunk, required_buffs, min_quality, max_quality))
        
        print(f"Обрабатываем {len(all_combinations)} комбинаций в {len(chunks)} чанках")
        
        # Параллельная обработка
        start_time = time.time()
        results = []
        
        with ProcessPoolExecutor(max_workers=self.num_processes) as executor:
            # Отправляем задачи
            future_to_chunk = {
                executor.submit(self.process_combination_chunk, chunk): i 
                for i, chunk in enumerate(chunks)
            }
            
            # Собираем результаты
            for future in as_completed(future_to_chunk):
                chunk_results = future.result()
                results.extend(chunk_results)
                
                # Показываем прогресс
                chunk_num = future_to_chunk[future]
                print(f"Завершен чанк {chunk_num + 1}/{len(chunks)}")
        
        # Сортируем результаты по score
        results.sort(key=lambda x: x[1], reverse=True)
        
        # Сохраняем в кэш
        self.cache[cache_key] = results[:100]  # Сохраняем топ-100
        self.save_cache()
        
        elapsed_time = time.time() - start_time
        print(f"Обработка завершена за {elapsed_time:.2f} секунд")
        
        return results[:100]

class AdaptiveOptimizer:
    """Адаптивный оптимизатор, который выбирает лучший метод"""
    
    def __init__(self):
        self.parallel_optimizer = ParallelArtifactOptimizer()
        if OPTIMIZED_ALGORITHM_AVAILABLE:
            self.simple_optimizer = OptimizedArtifactOptimizer()
        else:
            # Создаем заглушку если оптимизированный алгоритм недоступен
            self.simple_optimizer = type('DummyOptimizer', (), {
                'optimize_with_branch_and_bound': lambda *args, **kwargs: []
            })()
    
    def choose_optimization_method(self, artifacts, required_buffs, max_slots):
        """Выбирает оптимальный метод оптимизации"""
        total_combinations = len(artifacts) ** max_slots
        
        if total_combinations < 10000:
            return "simple"
        elif total_combinations < 100000:
            return "branch_and_bound"
        else:
            return "parallel"
    
    def optimize(self, artifacts, required_buffs, max_slots, min_quality, max_quality):
        """Адаптивная оптимизация"""
        method = self.choose_optimization_method(artifacts, required_buffs, max_slots)
        
        print(f"Выбран метод оптимизации: {method}")
        
        if method == "simple":
            return self.simple_optimizer.optimize_with_branch_and_bound(
                artifacts, required_buffs, max_slots, min_quality, max_quality
            )
        elif method == "parallel":
            return self.parallel_optimizer.parallel_optimize(
                artifacts, required_buffs, max_slots, min_quality, max_quality
            )
        else:
            # branch_and_bound
            return self.simple_optimizer.optimize_with_branch_and_bound(
                artifacts, required_buffs, max_slots, min_quality, max_quality
            )

# Пример использования
if __name__ == "__main__":
    adaptive_optimizer = AdaptiveOptimizer()
    # Здесь будет загрузка артефактов и запуск адаптивной оптимизации 