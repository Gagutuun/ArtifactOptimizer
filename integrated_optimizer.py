import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from itertools import combinations_with_replacement, combinations
from collections import defaultdict

# Проверяем доступность tqdm
try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    print("tqdm недоступен, будет использована заглушка")
    # Создаем заглушку для tqdm
    def tqdm(iterable, **kwargs):
        return iterable

import os
import math
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, as_completed
import pickle
import hashlib
from functools import lru_cache
import time

# Проверяем доступность numpy
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    print("NumPy недоступен, будет использована заглушка для математических функций")
    # Создаем заглушку для numpy
    class np:
        @staticmethod
        def exp(x):
            import math
            return math.exp(x)
        
        @staticmethod
        def sqrt(x):
            import math
            return math.sqrt(x)

from typing import List, Dict, Set, Tuple, Optional

# Проверяем доступность AdvancedScoringSystem
try:
    from improved_scoring import AdvancedScoringSystem
    ADVANCED_SCORING_AVAILABLE = True
except ImportError:
    ADVANCED_SCORING_AVAILABLE = False
    print("AdvancedScoringSystem недоступен, будет использована заглушка")
    # Создаем заглушку
    class AdvancedScoringSystem:
        def __init__(self):
            self.buff_weights = self.load_buff_weights()
        
        def load_buff_weights(self):
            return {
                "Живучесть": 1.5,
                "Пулестойкость": 1.3,
                "Точность": 1.2,
                "Скорость передвижения": 1.1,
                "Скорость перезарядки": 1.0,
                "Эффективность лечения": 1.4,
                "Горение": 1.6,
                "Кровотечение": 1.6,
                "Биологическое заражение": -2.0,
                "Радиация": -2.0,
                "Пси-излучение": -1.5,
                "Температура": -1.8,
                "Холод": -1.2
            }
        
        def calculate_requirement_score(self, all_effects, required_buffs, max_buffs):
            return 0
        
        def calculate_debuff_score(self, all_effects):
            return 0
        
        def calculate_synergy_score(self, artifacts):
            return 0
        
        def calculate_efficiency_score(self, container):
            return 0

# Глобальная переменная для отслеживания загрузки модулей
_MODULES_LOADED = False

def _load_modules_once():
    """Загружает модули только один раз"""
    global _MODULES_LOADED
    if not _MODULES_LOADED:
        _MODULES_LOADED = True
        return True
    return False

class IntegratedArtifactOptimizer:
    """
    Интегрированный оптимизатор артефактов, объединяющий все улучшения:
    - Умная предварительная фильтрация
    - Параллельная обработка
    - Кэширование
    - Многокритериальная оценка
    - Адаптивный выбор метода
    """
    
    def __init__(self, num_processes=None):
        self.num_processes = num_processes or mp.cpu_count()
        self.cache_file = "integrated_cache.pkl"
        self.cache = self.load_cache()
        self.buff_index = defaultdict(list)
        self.synergy_cache = {}
        if ADVANCED_SCORING_AVAILABLE:
            self.scoring_system = AdvancedScoringSystem()
        else:
            # Создаем заглушку если AdvancedScoringSystem недоступен
            self.scoring_system = type('DummyScoringSystem', (), {
                'calculate_requirement_score': lambda *args, **kwargs: 0,
                'calculate_debuff_score': lambda *args, **kwargs: 0,
                'calculate_synergy_score': lambda *args, **kwargs: 0,
                'calculate_efficiency_score': lambda *args, **kwargs: 0
            })()
        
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
    
    def build_buff_index(self, artifacts):
        """Создает индекс артефактов по баффам"""
        self.buff_index.clear()
        
        for artifact in artifacts:
            for buff in artifact.base_buffs:
                self.buff_index[buff].append(artifact)
        
        # Сортируем артефакты по силе баффа
        for buff in self.buff_index:
            self.buff_index[buff].sort(
                key=lambda a: a.base_buffs.get(buff, 0),
                reverse=True
            )
    
    def smart_filter_artifacts(self, artifacts, required_buffs, max_buffs):
        """Умная фильтрация артефактов с учетом синергии"""
        print(f"[DEBUG] Начало умной фильтрации артефактов")
        print(f"[DEBUG] Всего артефактов на входе: {len(artifacts)}")
        
        # Объединяем required_buffs и max_buffs для поиска
        all_required = set(required_buffs.keys()) | set(max_buffs)
        print(f"[DEBUG] Требуемые баффы: {all_required}")
        print(f"[DEBUG] Required_buffs: {required_buffs}")
        print(f"[DEBUG] Max_buffs: {max_buffs}")
        
        # Находим артефакты для каждого требуемого баффа
        artifact_scores = defaultdict(float)
        artifact_coverage = defaultdict(set)
        
        for buff in all_required:
            if buff in self.buff_index:
                available_artifacts = self.buff_index[buff][:20]  # Топ-20 артефактов для каждого баффа
                print(f"[DEBUG] Бафф '{buff}': найдено {len(available_artifacts)} артефактов")
                
                for artifact in available_artifacts:
                    artifact_scores[artifact] += artifact.base_buffs.get(buff, 0)
                    artifact_coverage[artifact].add(buff)
            else:
                print(f"[DEBUG] ВНИМАНИЕ: Бафф '{buff}' не найден в индексе!")
        
        print(f"[DEBUG] Артефактов с баффами: {len(artifact_scores)}")
        
        # Сортируем по покрытию и силе баффов
        def score_artifact(artifact):
            coverage_score = len(artifact_coverage[artifact]) / len(all_required) if all_required else 0
            buff_score = artifact_scores[artifact]
            return coverage_score * 0.7 + buff_score * 0.3
        
        candidates = list(artifact_scores.keys())
        candidates.sort(key=score_artifact, reverse=True)
        
        # Показываем топ-5 кандидатов
        print(f"[DEBUG] Топ-5 кандидатов:")
        for i, art in enumerate(candidates[:5]):
            coverage = len(artifact_coverage[art]) / len(all_required) if all_required else 0
            buff_score = artifact_scores[art]
            final_score = score_artifact(art)
            print(f"  {i+1}. {art.name}: покрытие={coverage:.2f}, баффы={buff_score:.1f}, итоговый={final_score:.2f}")
        
        result = candidates[:min(50, len(candidates))]
        print(f"[DEBUG] Отобрано кандидатов: {len(result)}")
        
        return result
    
    def choose_optimization_method(self, artifacts, required_buffs, max_slots):
        """Выбирает оптимальный метод оптимизации"""
        total_combinations = len(artifacts) ** max_slots
        
        print(f"[DEBUG] Выбор метода оптимизации:")
        print(f"[DEBUG] Артефактов: {len(artifacts)}")
        print(f"[DEBUG] Слотов: {max_slots}")
        print(f"[DEBUG] Общее количество комбинаций: {total_combinations}")
        
        if total_combinations < 50000:
            method = "branch_and_bound"
            print(f"[DEBUG] Выбран branch_and_bound (комбинаций < 50,000)")
        else:
            method = "parallel"
            print(f"[DEBUG] Выбран parallel (комбинаций >= 50,000)")
        
        return method
    
    def optimize_with_branch_and_bound(self, artifacts, required_buffs, max_slots, 
                                     min_quality, max_quality, max_buffs):
        """Оптимизированный поиск с методом ветвей и границ"""
        
        best_combinations = []
        best_score = float('-inf')
        
        def evaluate_combination(combo):
            """Оценивает комбинацию артефактов"""
            if not combo:
                return float('-inf')
            
            # Рассчитываем баффы с оптимальными параметрами
            total_buffs = defaultdict(float)
            for art in combo:
                if art.is_user_artifact:
                    buffs = art.calculate_buffs()
                else:
                    # Используем максимальные параметры для оценки
                    temp_art = type('TempArtifact', (), {
                        'base_buffs': art.base_buffs,
                        'additional_features': art.additional_features,
                        'quality': max_quality,
                        'potential': 15
                    })()
                    buffs = art.calculate_buffs()
                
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
            
            # Добавляем бонус за синергию
            synergy = self.calculate_synergy_score(combo)
            score += synergy
            
            return score
        
        def explore_combinations(current_combo, remaining_slots, start_idx):
            nonlocal best_score
            
            # Оцениваем текущую комбинацию
            current_score = evaluate_combination(current_combo)
            
            # Обновляем лучший результат
            if current_score > best_score:
                best_score = current_score
                best_combinations.append((current_combo.copy(), current_score))
                best_combinations.sort(key=lambda x: x[1], reverse=True)
                best_combinations = best_combinations[:10]
            
            if remaining_slots == 0:
                return
            
            # Верхняя граница для оставшихся слотов
            max_possible_bonus = remaining_slots * 50
            if current_score + max_possible_bonus <= best_score:
                return  # Отсекаем ветку
            
            # Перебираем артефакты
            for i in range(start_idx, len(artifacts)):
                art = artifacts[i]
                if art not in current_combo:
                    current_combo.append(art)
                    explore_combinations(current_combo, remaining_slots - 1, i + 1)
                    current_combo.pop()
        
        explore_combinations([], max_slots, 0)
        
        return [combo for combo, score in best_combinations]
    
    def calculate_synergy_score(self, artifacts):
        """Вычисляет синергию между артефактами"""
        if len(artifacts) < 2:
            return 0.0
        
        # Кэшируем результат
        cache_key = tuple(sorted(a.name for a in artifacts))
        if cache_key in self.synergy_cache:
            return self.synergy_cache[cache_key]
        
        synergy_score = 0.0
        
        # Проверяем комплементарность баффов
        all_buffs = defaultdict(float)
        for art in artifacts:
            for buff, value in art.base_buffs.items():
                all_buffs[buff] += value
        
        # Штраф за избыточность баффов
        for buff, total_value in all_buffs.items():
            if total_value > 50:  # Избыточность
                synergy_score -= (total_value - 50) * 0.1
        
        # Бонус за разнообразие баффов
        unique_buffs = len(all_buffs)
        synergy_score += unique_buffs * 0.5
        
        self.synergy_cache[cache_key] = synergy_score
        return synergy_score
    
    def parallel_optimize(self, artifacts, required_buffs, max_slots, min_quality, max_quality):
        """Параллельная оптимизация комбинаций"""
        
        print(f"[DEBUG] Начало параллельной оптимизации")
        print(f"[DEBUG] Артефактов: {len(artifacts)}")
        print(f"[DEBUG] Требуемые баффы: {required_buffs}")
        print(f"[DEBUG] Макс слотов: {max_slots}")
        print(f"[DEBUG] Качество: {min_quality}-{max_quality}")
        
        # Проверяем кэш
        cache_key = self.get_cache_key(artifacts, required_buffs, max_slots, min_quality, max_quality)
        if cache_key in self.cache:
            print("Используем кэшированный результат")
            return self.cache[cache_key]
        
        # Генерируем все комбинации
        print(f"[DEBUG] Генерируем комбинации...")
        all_combinations = list(combinations_with_replacement(artifacts, max_slots))
        print(f"[DEBUG] Сгенерировано комбинаций: {len(all_combinations)}")
        
        # Разбиваем на чанки для параллельной обработки
        chunk_size = max(1, len(all_combinations) // self.num_processes)
        chunks = []
        
        for i in range(0, len(all_combinations), chunk_size):
            chunk = all_combinations[i:i + chunk_size]
            chunks.append((chunk, required_buffs, min_quality, max_quality))
        
        print(f"[DEBUG] Разбито на чанков: {len(chunks)}")
        print(f"[DEBUG] Размер чанка: {chunk_size}")
        print(f"[DEBUG] Количество процессов: {self.num_processes}")
        
        # Параллельная обработка
        start_time = time.time()
        results = []
        
        print(f"[DEBUG] Запускаем параллельную обработку...")
        
        with ProcessPoolExecutor(max_workers=self.num_processes) as executor:
            future_to_chunk = {
                executor.submit(self.process_combination_chunk, chunk): i 
                for i, chunk in enumerate(chunks)
            }
            
            completed_chunks = 0
            total_results = 0
            
            for future in as_completed(future_to_chunk):
                chunk_results = future.result()
                results.extend(chunk_results)
                
                chunk_num = future_to_chunk[future]
                completed_chunks += 1
                total_results += len(chunk_results)
                
                print(f"[DEBUG] Завершен чанк {chunk_num + 1}/{len(chunks)} - найдено {len(chunk_results)} результатов")
                print(f"[DEBUG] Общий прогресс: {completed_chunks}/{len(chunks)} чанков, {total_results} результатов")
        
        # Сортируем результаты по score
        results.sort(key=lambda x: x[1], reverse=True)
        
        print(f"[DEBUG] Обработка завершена за {time.time() - start_time:.2f} секунд")
        print(f"[DEBUG] Всего найдено результатов: {len(results)}")
        
        if results:
            print(f"[DEBUG] Лучший score: {results[0][1]}")
            print(f"[DEBUG] Худший score: {results[-1][1]}")
            print(f"[DEBUG] Топ-5 результатов:")
            for i, (combo, score) in enumerate(results[:5]):
                print(f"  {i+1}. Score: {score}, Артефакты: {[art.name for art in combo]}")
                # Показываем баффы для лучших комбинаций
                total_buffs = defaultdict(float)
                for art in combo:
                    buffs = art.calculate_buffs()
                    for buff, value in buffs.items():
                        total_buffs[buff] += value
                print(f"     Баффы: {dict(total_buffs)}")
        else:
            print(f"[DEBUG] ВНИМАНИЕ: Не найдено ни одного результата!")
            print(f"[DEBUG] Возможные причины:")
            print(f"  - Слишком строгие требования к баффам")
            print(f"  - Недостаточно артефактов для требуемых баффов")
            print(f"  - Ошибки в оценке комбинаций")
        
        # Сохраняем в кэш
        self.cache[cache_key] = results[:100]
        self.save_cache()
        
        return results[:100]
    
    def get_cache_key(self, artifacts, required_buffs, max_slots, min_quality, max_quality):
        """Создает ключ кэша для комбинации параметров"""
        params_str = f"{len(artifacts)}_{required_buffs}_{max_slots}_{min_quality}_{max_quality}"
        return hashlib.md5(params_str.encode()).hexdigest()
    
    def process_combination_chunk(self, chunk_data):
        """Обрабатывает чанк комбинаций в отдельном процессе"""
        try:
            combinations, required_buffs, min_quality, max_quality = chunk_data
            results = []
            
            total_combinations = len(combinations)
            processed = 0
            valid_results = 0
            
            print(f"[DEBUG] Обрабатываю чанк с {total_combinations} комбинациями")
            
            for combo in combinations:
                try:
                    score = self.evaluate_combination_parallel(combo, required_buffs, min_quality, max_quality)
                    processed += 1
                    
                    if score > -1000:
                        results.append((combo, score))
                        valid_results += 1
                        
                        # Показываем прогресс каждые 10% обработанных комбинаций
                        if processed % max(1, total_combinations // 10) == 0:
                            progress = (processed / total_combinations) * 100
                            print(f"[DEBUG] Прогресс чанка: {progress:.1f}% ({processed}/{total_combinations}), найдено {valid_results}")
                            
                except Exception as e:
                    # Пропускаем проблемные комбинации
                    processed += 1
                    continue
            
            print(f"[DEBUG] Чанк завершен: обработано {processed}/{total_combinations}, найдено {valid_results} результатов")
            return results
            
        except Exception as e:
            print(f"[DEBUG] Ошибка в обработке чанка: {e}")
            return []
    
    def evaluate_combination_parallel(self, combo, required_buffs, min_quality, max_quality):
        """Оценивает комбинацию артефактов (для параллельной обработки)"""
        try:
            total_buffs = defaultdict(float)
            
            # Собираем все баффы от артефактов
            for art in combo:
                try:
                    buffs = art.calculate_buffs()
                    for buff, value in buffs.items():
                        total_buffs[buff] += value
                except Exception as e:
                    # Пропускаем артефакты с ошибками
                    continue
            
            # Проверяем соответствие требованиям
            score = 0
            missing_buffs = []
            failed_requirements = []
            
            # Обрабатываем required_buffs (обязательные требования)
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
                            failed_requirements.append(f"{buff}: нужно >{need}, есть {total_buffs[buff]}")
                    else:
                        try:
                            target = float(required)
                            deviation = abs(total_buffs[buff] - target)
                            score -= deviation
                            if deviation > 5:  # Если отклонение большое
                                failed_requirements.append(f"{buff}: нужно {target}, есть {total_buffs[buff]}")
                        except:
                            score -= 100
                            failed_requirements.append(f"{buff}: неверный формат требования '{required}'")
                else:
                    score -= 100
                    missing_buffs.append(buff)
            
            # Если required_buffs пустой, но есть max_buffs - это максимизация
            if not required_buffs:
                # Бонус за наличие любых баффов
                score += sum(total_buffs.values()) * 0.1
                
                # Дополнительный бонус за разнообразие баффов
                unique_buffs = len(total_buffs)
                score += unique_buffs * 2
            
            # Отладочная информация для плохих комбинаций
            if score < -50:  # Только для очень плохих комбинаций
                print(f"[DEBUG] Плохая комбинация (score={score}):")
                print(f"  Артефакты: {[art.name for art in combo]}")
                if missing_buffs:
                    print(f"  Отсутствуют баффы: {missing_buffs}")
                if failed_requirements:
                    print(f"  Не выполнены требования: {failed_requirements}")
                print(f"  Доступные баффы: {dict(total_buffs)}")
            
            return score
        except Exception as e:
            print(f"[DEBUG] Ошибка в evaluate_combination_parallel: {e}")
            return -1000  # Возвращаем очень низкий score при ошибке
    
    def check_debuff_limits(self, container, max_allowed_debuffs):
        """Проверяет, не превышены ли лимиты дебаффов для контейнера"""
        if not max_allowed_debuffs:
            return True
        tdb = container.calculate_total_debuffs() if hasattr(container, 'calculate_total_debuffs') else {}
        # Для "Холод" считаем сумму по всем артефактам
        if hasattr(container, 'artifacts'):
            tdb["Холод"] = sum(a.calculate_debuffs().get("Холод", 0) for a in container.artifacts)
        for db, lim in max_allowed_debuffs.items():
            if tdb.get(db, 0) > lim:
                return False
        return True

    def optimize(self, artifacts, required_buffs, max_slots, min_quality, max_quality, max_buffs, max_allowed_debuffs=None):
        """Основной метод оптимизации"""
        
        print(f"[DEBUG] === НАЧАЛО ОПТИМИЗАЦИИ ===")
        print(f"[DEBUG] Всего артефактов: {len(artifacts)}")
        print(f"[DEBUG] Требуемые баффы: {required_buffs}")
        print(f"[DEBUG] Max баффы: {max_buffs}")
        print(f"[DEBUG] Слоты: {max_slots}")
        print(f"[DEBUG] Качество: {min_quality}-{max_quality}")
        print(f"[DEBUG] Лимиты дебаффов: {max_allowed_debuffs}")
        
        # Строим индекс артефактов
        self.build_buff_index(artifacts)
        
        # Умная фильтрация
        filtered_artifacts = self.smart_filter_artifacts(artifacts, required_buffs, max_buffs)
        print(f"[DEBUG] После фильтрации артефактов: {len(filtered_artifacts)}")
        
        # Выбираем метод оптимизации
        method = self.choose_optimization_method(filtered_artifacts, required_buffs, max_slots)
        print(f"[DEBUG] Выбран метод оптимизации: {method}")
        print(f"[DEBUG] Количество отфильтрованных артефактов: {len(filtered_artifacts)}")
        
        if method == "branch_and_bound":
            print(f"[DEBUG] Запускаем branch_and_bound...")
            results = self.optimize_with_branch_and_bound(
                filtered_artifacts, required_buffs, max_slots, min_quality, max_quality, max_buffs
            )
        elif method == "parallel":
            print(f"[DEBUG] Запускаем parallel...")
            results = self.parallel_optimize(
                filtered_artifacts, required_buffs, max_slots, min_quality, max_quality
            )
        else:
            print(f"[DEBUG] Запускаем multi_objective...")
            results = self.multi_objective_optimize(
                filtered_artifacts, required_buffs, max_slots, min_quality, max_quality, max_buffs, max_allowed_debuffs
            )
        
        print(f"[DEBUG] Получено результатов до фильтрации: {len(results)}")
        
        # Фильтрация по лимитам дебаффов
        if max_allowed_debuffs:
            print(f"[DEBUG] Применяем фильтрацию по лимитам дебаффов...")
            filtered_results = []
            filtered_count = 0
            
            for combo, score in results:
                # Создаем простой временный контейнер для проверки лимитов
                debuffs_sum = defaultdict(float)
                for art in combo:
                    art_debuffs = art.calculate_debuffs()
                    for debuff, value in art_debuffs.items():
                        debuffs_sum[debuff] += value
                
                # Проверяем лимиты
                valid = True
                exceeded_debuffs = []
                for db, lim in max_allowed_debuffs.items():
                    if debuffs_sum.get(db, 0) > lim:
                        valid = False
                        exceeded_debuffs.append(f"{db}: {debuffs_sum.get(db, 0)} > {lim}")
                
                if valid:
                    filtered_results.append((combo, score))
                else:
                    filtered_count += 1
                    if filtered_count <= 10:  # Показываем только первые 10 отфильтрованных
                        print(f"[DEBUG] Комбинация отфильтрована по дебаффам: {exceeded_debuffs}")
            
            print(f"[DEBUG] Отфильтровано комбинаций по дебаффам: {filtered_count}")
            print(f"[DEBUG] После фильтрации по дебаффам: {len(filtered_results)} результатов")
            
            # Если все комбинации отфильтрованы, пробуем с контрартефактами
            if not filtered_results and results:
                print(f"[DEBUG] Все комбинации отфильтрованы, пробуем с контрартефактами...")
                filtered_results = self.optimize_with_counterartifacts(
                    artifacts, required_buffs, max_slots, min_quality, max_quality, max_buffs, max_allowed_debuffs
                )
            
            results = filtered_results[:10]
        else:
            results = results[:10]
        
        print(f"[DEBUG] Финальный результат: {len(results)} комбинаций")
        if results:
            print(f"[DEBUG] Лучший score: {results[0][1]}")
            print(f"[DEBUG] Лучшая комбинация: {[art.name for art in results[0][0]]}")
        else:
            print(f"[DEBUG] ВНИМАНИЕ: Не найдено подходящих комбинаций!")
            print(f"[DEBUG] Возможные причины:")
            print(f"  - Слишком строгие лимиты дебаффов")
            print(f"  - Недостаточно артефактов с подходящими характеристиками")
            print(f"  - Проблемы в логике оценки комбинаций")
            print(f"  - Не найдено подходящих контрартефактов")
        
        print(f"[DEBUG] === КОНЕЦ ОПТИМИЗАЦИИ ===")
        return results

    def multi_objective_optimize(self, artifacts, required_buffs, max_slots, min_quality, max_quality, max_buffs, max_allowed_debuffs=None):
        """Многокритериальная оптимизация"""
        
        print(f"[DEBUG] Начало многокритериальной оптимизации")
        print(f"[DEBUG] Артефактов: {len(artifacts)}")
        print(f"[DEBUG] Слотов: {max_slots}")
        
        # Генерируем комбинации
        combinations = list(combinations_with_replacement(artifacts, max_slots))
        print(f"[DEBUG] Сгенерировано комбинаций: {len(combinations)}")
        
        # Оцениваем каждую комбинацию
        multi_objective_scores = []
        
        for i, combo in enumerate(tqdm(combinations, desc="Многокритериальная оценка")):
            try:
                scores = self.evaluate_multi_objective(combo, required_buffs, max_buffs)
                multi_objective_scores.append((combo, scores))
                
                # Показываем прогресс каждые 10%
                if (i + 1) % max(1, len(combinations) // 10) == 0:
                    progress = ((i + 1) / len(combinations)) * 100
                    print(f"[DEBUG] Прогресс multi_objective: {progress:.1f}% ({i+1}/{len(combinations)})")
                    
            except Exception as e:
                print(f"[DEBUG] Ошибка в оценке комбинации {i}: {e}")
                continue
        
        print(f"[DEBUG] Оценено комбинаций: {len(multi_objective_scores)}")
        
        # Находим парето-оптимальные решения
        pareto_front = self.find_pareto_front(multi_objective_scores)
        print(f"[DEBUG] Парето-оптимальных решений: {len(pareto_front)}")
        
        # Ранжируем по взвешенной сумме
        weights = {
            'requirement_match': 0.4,
            'debuff_minimization': 0.25,
            'synergy': 0.2,
            'efficiency': 0.15
        }
        
        weighted_scores = []
        for combo, scores in pareto_front:
            weighted_score = sum(scores[key] * weights[key] for key in weights)
            weighted_scores.append((combo, weighted_score))
        
        weighted_scores.sort(key=lambda x: x[1], reverse=True)
        print(f"[DEBUG] Лучший weighted_score: {weighted_scores[0][1] if weighted_scores else 'N/A'}")
        
        # Фильтрация по лимитам дебаффов
        if max_allowed_debuffs:
            print(f"[DEBUG] Применяем фильтрацию по лимитам дебаффов...")
            filtered_results = []
            filtered_count = 0
            
            for combo, score in weighted_scores:
                # Создаем простой временный контейнер для проверки лимитов
                debuffs_sum = defaultdict(float)
                for art in combo:
                    art_debuffs = art.calculate_debuffs()
                    for debuff, value in art_debuffs.items():
                        debuffs_sum[debuff] += value
                
                # Проверяем лимиты
                valid = True
                for db, lim in max_allowed_debuffs.items():
                    if debuffs_sum.get(db, 0) > lim:
                        valid = False
                        break
                
                if valid:
                    filtered_results.append((combo, score))
                else:
                    filtered_count += 1
            
            print(f"[DEBUG] Отфильтровано по дебаффам: {filtered_count}")
            print(f"[DEBUG] Осталось результатов: {len(filtered_results)}")
            return filtered_results[:10]
        
        return weighted_scores[:10]
    
    def evaluate_multi_objective(self, combo, required_buffs, max_buffs):
        """Оценивает комбинацию по нескольким критериям"""
        # Создаем временный контейнер
        temp_container = type('TempContainer', (), {
            'artifacts': combo
        })()
        
        # Вычисляем эффекты напрямую
        all_effects = defaultdict(float)
        for art in combo:
            buffs = art.calculate_buffs()
            debuffs = art.calculate_debuffs()
            
            for buff, value in buffs.items():
                all_effects[buff] += value
            
            for debuff, value in debuffs.items():
                all_effects[debuff] += value
        
        all_effects = dict(all_effects)
        
        scores = {
            'requirement_match': self.scoring_system.calculate_requirement_score(
                all_effects, required_buffs, max_buffs
            ),
            'debuff_minimization': self.scoring_system.calculate_debuff_score(all_effects),
            'synergy': self.scoring_system.calculate_synergy_score(combo),
            'efficiency': self.scoring_system.calculate_efficiency_score(temp_container)
        }
        
        return scores
    
    def find_pareto_front(self, multi_objective_scores):
        """Находит парето-оптимальные решения"""
        pareto_front = []
        
        for combo, scores in multi_objective_scores:
            is_dominated = False
            
            for other_combo, other_scores in multi_objective_scores:
                if combo != other_combo:
                    # Проверяем, доминирует ли other_combo над combo
                    dominates = True
                    for key in scores:
                        if other_scores[key] < scores[key]:
                            dominates = False
                            break
                    
                    if dominates:
                        is_dominated = True
                        break
            
            if not is_dominated:
                pareto_front.append((combo, scores))
        
        return pareto_front
    
    def calculate_effects_for_combo(self, combo):
        """Вычисляет эффекты для комбинации"""
        all_effects = defaultdict(float)
        
        for art in combo:
            buffs = art.calculate_buffs()
            debuffs = art.calculate_debuffs()
            
            for buff, value in buffs.items():
                all_effects[buff] += value
            
            for debuff, value in debuffs.items():
                all_effects[debuff] += value
        
        return dict(all_effects)

    def find_counterartifacts(self, combo, max_allowed_debuffs, all_artifacts):
        """Находит контрартефакты для компенсации дебаффов"""
        print(f"[DEBUG] Поиск контрартефактов для комбинации: {[art.name for art in combo]}")
        
        # Вычисляем текущие дебаффы
        current_debuffs = defaultdict(float)
        for art in combo:
            debuffs = art.calculate_debuffs()
            for debuff, value in debuffs.items():
                current_debuffs[debuff] += value
        
        print(f"[DEBUG] Текущие дебаффы: {dict(current_debuffs)}")
        
        # Находим превышенные лимиты
        exceeded_debuffs = {}
        for db, lim in max_allowed_debuffs.items():
            if current_debuffs.get(db, 0) > lim:
                exceeded_debuffs[db] = current_debuffs[db] - lim
        
        if not exceeded_debuffs:
            print(f"[DEBUG] Дебаффы в пределах лимитов, контрартефакты не нужны")
            return combo
        
        print(f"[DEBUG] Превышенные дебаффы: {exceeded_debuffs}")
        
        # Ищем артефакты, которые могут компенсировать дебаффы
        counterartifacts = []
        remaining_slots = 6 - len(combo)  # Предполагаем максимум 6 слотов
        
        for db, excess in exceeded_debuffs.items():
            print(f"[DEBUG] Ищем контрартефакты для '{db}' (избыток: {excess})")
            
            # Ищем артефакты с отрицательными значениями этого дебаффа
            candidates = []
            for art in all_artifacts:
                if art not in combo and art not in counterartifacts:
                    debuffs = art.calculate_debuffs()
                    if db in debuffs and debuffs[db] < 0:  # Отрицательный дебафф = компенсация
                        compensation = abs(debuffs[db])
                        candidates.append((art, compensation))
            
            # Сортируем по силе компенсации
            candidates.sort(key=lambda x: x[1], reverse=True)
            
            print(f"[DEBUG] Найдено кандидатов для '{db}': {len(candidates)}")
            
            # Добавляем лучшие контрартефакты
            for art, compensation in candidates[:2]:  # Берем максимум 2 контрартефакта на дебафф
                if len(counterartifacts) < remaining_slots:
                    counterartifacts.append(art)
                    print(f"[DEBUG] Добавлен контрартефакт '{art.name}' (компенсация {db}: {compensation})")
        
        if counterartifacts:
            print(f"[DEBUG] Найдено контрартефактов: {len(counterartifacts)}")
            return combo + counterartifacts
        else:
            print(f"[DEBUG] Контрартефакты не найдены")
            return combo
    
    def optimize_with_counterartifacts(self, artifacts, required_buffs, max_slots, min_quality, max_quality, max_buffs, max_allowed_debuffs):
        """Оптимизация с учетом контрартефактов"""
        print(f"[DEBUG] === ОПТИМИЗАЦИЯ С КОНТРАРТЕФАКТАМИ ===")
        
        # Сначала находим лучшие комбинации без учета дебаффов
        initial_results = self.parallel_optimize(artifacts, required_buffs, max_slots, min_quality, max_quality)
        
        if not initial_results:
            print(f"[DEBUG] Не найдено начальных комбинаций")
            return []
        
        print(f"[DEBUG] Найдено начальных комбинаций: {len(initial_results)}")
        
        # Для каждой комбинации ищем контрартефакты
        final_results = []
        
        for combo, score in initial_results[:20]:  # Проверяем топ-20
            print(f"[DEBUG] Обрабатываем комбинацию с score {score}")
            
            # Проверяем, нужны ли контрартефакты
            current_debuffs = defaultdict(float)
            for art in combo:
                debuffs = art.calculate_debuffs()
                for debuff, value in debuffs.items():
                    current_debuffs[debuff] += value
            
            # Проверяем лимиты
            valid = True
            exceeded_debuffs = []
            for db, lim in max_allowed_debuffs.items():
                if current_debuffs.get(db, 0) > lim:
                    valid = False
                    exceeded_debuffs.append(f"{db}: {current_debuffs.get(db, 0)} > {lim}")
            
            if valid:
                print(f"[DEBUG] Комбинация уже соответствует лимитам")
                final_results.append((combo, score))
            else:
                print(f"[DEBUG] Комбинация превышает лимиты: {exceeded_debuffs}")
                
                # Ищем контрартефакты
                improved_combo = self.find_counterartifacts(combo, max_allowed_debuffs, artifacts)
                
                if len(improved_combo) > len(combo):
                    # Пересчитываем score с контрартефактами
                    new_score = self.evaluate_combination_parallel(improved_combo, required_buffs, min_quality, max_quality)
                    
                    # Проверяем, что с контрартефактами лимиты соблюдены
                    final_debuffs = defaultdict(float)
                    for art in improved_combo:
                        debuffs = art.calculate_debuffs()
                        for debuff, value in debuffs.items():
                            final_debuffs[debuff] += value
                    
                    final_valid = True
                    for db, lim in max_allowed_debuffs.items():
                        if final_debuffs.get(db, 0) > lim:
                            final_valid = False
                            break
                    
                    if final_valid:
                        print(f"[DEBUG] Комбинация исправлена контрартефактами, новый score: {new_score}")
                        final_results.append((improved_combo, new_score))
                    else:
                        print(f"[DEBUG] Контрартефакты не помогли")
                else:
                    print(f"[DEBUG] Контрартефакты не найдены")
        
        print(f"[DEBUG] Финальных результатов с контрартефактами: {len(final_results)}")
        return final_results[:10]

# Пример использования
if __name__ == "__main__":
    optimizer = IntegratedArtifactOptimizer()
    # Здесь будет загрузка артефактов и запуск интегрированной оптимизации 