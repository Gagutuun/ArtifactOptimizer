import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from itertools import combinations_with_replacement, combinations
from collections import defaultdict
from tqdm import tqdm
import os
import math
import time
import pickle

# Импортируем загрузчик данных STALCRAFT
try:
    from stalcraft_data_loader import StalcraftDataLoader, load_stalcraft_artifacts, auto_update_artifacts, load_cached_artifacts
    STALCRAFT_LOADER_AVAILABLE = True
except ImportError:
    STALCRAFT_LOADER_AVAILABLE = False
    print("Модуль stalcraft_data_loader недоступен. Функция загрузки из репозитория отключена.")

# Глобальная переменная для счетчика поисков
search_counter = 0

# Глобальный кэш для контрартефактов
counterartifact_cache = {}

def save_counterartifact_cache():
    """Сохраняет кэш контрартефактов в файл."""
    try:
        with open('counterartifact_cache.pkl', 'wb') as f:
            pickle.dump(counterartifact_cache, f)
        print(f"[DEBUG] Кэш контрартефактов сохранен: {len(counterartifact_cache)} записей")
    except Exception as e:
        print(f"[DEBUG] Ошибка сохранения кэша: {e}")

def load_counterartifact_cache():
    """Загружает кэш контрартефактов из файла."""
    global counterartifact_cache
    try:
        if os.path.exists('counterartifact_cache.pkl'):
            with open('counterartifact_cache.pkl', 'rb') as f:
                counterartifact_cache = pickle.load(f)
            print(f"[DEBUG] Кэш контрартефактов загружен: {len(counterartifact_cache)} записей")
            return True
        else:
            print("[DEBUG] Файл кэша контрартефактов не найден")
            return False
    except Exception as e:
        print(f"[DEBUG] Ошибка загрузки кэша: {e}")
        counterartifact_cache = {}
        return False

# Функция для логирования
def log_search(stage, data, search_number):
    filename = f"search_{search_number}.txt"
    with open(filename, "a", encoding="utf-8") as log_file:
        log_file.write(f"{stage}\n")
        for i, combo in enumerate(data, 1):
            artifacts = [art.name for art in combo]
            log_file.write(f"{i}. комбинация №{i}: {artifacts}\n")
        log_file.write("\n")

# Класс Artifact
class Artifact:
    def __init__(
        self,
        name,
        buffs,
        debuffs,
        quality,
        potential,
        additional_features,
        is_user_artifact=False,
        is_counterartifact=False  # Новое поле
    ):
        self.name = name
        self.base_buffs = buffs
        self.debuffs = debuffs
        try:
            self.quality = float(quality)
        except ValueError:
            raise ValueError(f"Invalid quality value for artifact '{name}': {quality}")
        try:
            self.potential = int(potential)
        except ValueError:
            raise ValueError(f"Invalid potential value for artifact '{name}': {potential}")
        self.additional_features = additional_features
        self.is_user_artifact = is_user_artifact
        self.is_counterartifact = is_counterartifact  # Новое поле

    def calculate_buffs(self, preferences=[]):
        adjusted_buffs = self.base_buffs.copy()
        additional_order = sorted(
            self.additional_features.keys(),
            key=lambda k: (k not in preferences, k)
        )
        additional_levels = self.potential // 5

        if additional_order:  # Проверяем, есть ли дополнительные характеристики
            for i in range(additional_levels):
                feat = additional_order[i % len(additional_order)]
                adjusted_buffs[feat] = adjusted_buffs.get(feat, 0) + self.additional_features[feat]
        # Если дополнительных характеристик нет, ничего не добавляем

        quality_multiplier = 1 + (self.quality - 100) / 100
        potential_multiplier = 1 + self.potential * 0.02
        final_buffs = {
            buff: val * quality_multiplier * potential_multiplier
            for buff, val in adjusted_buffs.items()
        }
        return final_buffs

    def calculate_debuffs(self):
        base_debuffs = self.debuffs
        min_debuffs = {k: v * 0.9 for k, v in base_debuffs.items()}
        if self.quality > 100:
            remainder = (self.quality - 100) % 10
            if remainder == 0:
                min_debuffs = base_debuffs.copy()
            else:
                for _ in range(int(remainder)):
                    min_debuffs = {k: v * 1.011 for k, v in min_debuffs.items()}
                min_debuffs = {k: round(v, 2) for k, v in min_debuffs.items()}
        else:
            factor = 1 - max(0, 100 - self.quality) * 0.003
            min_debuffs = {k: v * factor for k, v in min_debuffs.items()}
            min_debuffs = {k: round(v, 2) for k, v in min_debuffs.items()}
        return min_debuffs

    def __str__(self):
        buffs_str = ', '.join(f"{k}: {v}" for k, v in self.base_buffs.items())
        debuffs_str = ', '.join(f"{k}: {v}" for k, v in self.debuffs.items())
        additional_features_str = ', '.join(f"{k}: {v}" for k, v in self.additional_features.items())
        return (
            f"Artifact(Name: {self.name}, "
            f"Buffs: {buffs_str}, "
            f"Debuffs: {debuffs_str}, Quality: {self.quality}, "
            f"Potential: {self.potential}, Additional Features: {additional_features_str}, "
            f"is_user_artifact: {self.is_user_artifact})"
        )

    def to_dict(self):
        return {
            "name": self.name,
            "buffs": self.base_buffs,
            "debuffs": self.debuffs,
            "quality": self.quality,
            "potential": self.potential,
            "additional_features": self.additional_features,
            "is_user_artifact": self.is_user_artifact,
            "is_counterartifact": self.is_counterartifact  # Новое поле
        }

# Класс Container
class Container:
    def __init__(self, name, capacity, protection):
        self.name = name
        self.capacity = capacity
        self.protection = protection
        self.artifacts = []

    def add_artifact(self, artifact):
        if len(self.artifacts) < self.capacity:
            self.artifacts.append(artifact)
        else:
            raise ValueError("Container is full")

    def remove_artifact(self, artifact):
        self.artifacts.remove(artifact)

    def calculate_total_debuffs(self):
        ALLOWED_DEBUFFS = {"Биологическое заражение", "Радиация", "Пси-излучение", "Температура", "Холод"}
        # Параметры, которые могут быть как баффами, так и дебаффами в зависимости от знака
        DUAL_PARAMS = {
            "Пулестойкость", "Точность", "Скорость перезарядки", "Скорость передвижения",
            "Живучесть", "Эффективность лечения",
            "Реакция на электричество", "Реакция на ожог", "Реакция на разрыв", "Реакция на хим. ожог"
        }
        # Параметры, которые являются баффами при отрицательных значениях
        INVERSE_DUAL_PARAMS = {"Отдача", "Покачивание"}

        total_effects = defaultdict(float)

        # Собираем все эффекты (дебаффы и компенсации)
        for art in self.artifacts:
            debuffs = art.calculate_debuffs()
            buffs = art.calculate_buffs()

            # Добавляем дебаффы
            for debuff, value in debuffs.items():
                if debuff in ALLOWED_DEBUFFS:  # Учитываем только разрешенные дебаффы
                    total_effects[debuff] += value

            # Добавляем компенсации (отрицательные значения из баффов)
            for buff, value in buffs.items():
                if buff in ALLOWED_DEBUFFS and value < 0:  # Компенсации — это отрицательные значения
                    total_effects[buff] += value
                elif buff in DUAL_PARAMS and value < 0:  # Для DUAL_PARAMS отрицательные значения — дебаффы
                    total_effects[buff] += value
                elif buff in INVERSE_DUAL_PARAMS and value > 0:  # Для INVERSE_DUAL_PARAMS положительные значения — дебаффы
                    total_effects[buff] += value

        # Применяем защиту контейнера только к положительным значениям дебаффов (кроме "Холод")
        for effect_name, effect_value in list(total_effects.items()):
            if effect_name in ALLOWED_DEBUFFS and effect_name != "Холод" and effect_value > 0:
                total_effects[effect_name] *= (1 - self.protection / 100)

        return dict(total_effects)

    def calculate_total_buffs(self):
        # Параметры, которые могут быть как баффами, так и дебаффами в зависимости от знака
        DUAL_PARAMS = {
            "Пулестойкость", "Точность", "Скорость перезарядки", "Скорость передвижения",
            "Живучесть", "Эффективность лечения",
            "Реакция на электричество", "Реакция на ожог", "Реакция на разрыв", "Реакция на хим. ожог"
        }
        # Параметры, которые являются баффами при отрицательных значениях
        INVERSE_DUAL_PARAMS = {"Отдача", "Покачивание"}
        
        total_buffs = defaultdict(float)
        for art in self.artifacts:
            bf = art.calculate_buffs()
            for k, v in bf.items():
                # Для DUAL_PARAMS учитываем только положительные значения как баффы
                if k in DUAL_PARAMS:
                    if v > 0:
                        total_buffs[k] += v
                # Для INVERSE_DUAL_PARAMS учитываем только отрицательные значения как баффы
                elif k in INVERSE_DUAL_PARAMS:
                    if v < 0:
                        total_buffs[k] += v
                else:
                    total_buffs[k] += v
        return total_buffs

    def __str__(self):
        return (
            f"Container '{self.name}' (Capacity: {self.capacity}, "
            f"Protection: {self.protection}%, Artifacts: {len(self.artifacts)})"
        )

    def calculate_all_effects(self):
        """
        Единый метод для расчета всех эффектов (баффов и дебаффов).
        Правильно обрабатывает параметры, которые могут быть как баффами, так и дебаффами.
        """
        # Определение категорий параметров
        ALLOWED_DEBUFFS = {"Биологическое заражение", "Радиация", "Пси-излучение", "Температура", "Холод"}
        SPECIAL_BUFFS = {"Горение", "Кровотечение"}
        DUAL_PARAMS = {
            "Пулестойкость", "Точность", "Скорость перезарядки", "Скорость передвижения",
            "Живучесть", "Эффективность лечения",
            "Реакция на электричество", "Реакция на ожог", "Реакция на разрыв", "Реакция на хим. ожог"
        }
        INVERSE_DUAL_PARAMS = {"Отдача", "Покачивание"}
        
        # Словарь для накопления всех эффектов
        all_effects = defaultdict(float)
        
        # Собираем все эффекты от всех артефактов
        for art in self.artifacts:
            # Получаем баффы и дебаффы артефакта
            buffs = art.calculate_buffs()
            debuffs = art.calculate_debuffs()
            
            # Добавляем все эффекты в общий словарь
            for param, value in buffs.items():
                all_effects[param] += value
            for param, value in debuffs.items():
                all_effects[param] += value
        
        # Применяем защиту контейнера к дебаффам (кроме "Холод")
        for param in list(all_effects.keys()):
            if param in ALLOWED_DEBUFFS and param != "Холод" and all_effects[param] > 0:
                all_effects[param] *= (1 - self.protection / 100)
        
        return dict(all_effects)

# Функции перебора и проверки
def load_artifacts(filepath):
    with open(filepath, 'r', encoding='utf-8') as file:
        data = json.load(file)
    return [Artifact(**d, is_user_artifact=False) for d in data]

def find_artifacts_by_buffs(artifacts, required_buffs, max_buffs):
    start_time = time.time()
    print(f"[DEBUG] Начало find_artifacts_by_buffs: {time.strftime('%H:%M:%S')}")
    
    bset = set(required_buffs.keys()).union(set(max_buffs))
    print(f"[DEBUG] Ищем артефакты с баффами: {bset}")

    def has_req(artifact, bset):
        return any(bb in artifact.base_buffs for bb in bset)

    filter_start = time.time()
    matched = [a for a in artifacts if has_req(a, bset)]
    filter_time = time.time() - filter_start
    print(f"[DEBUG] Фильтрация артефактов: {filter_time:.3f} сек, найдено: {len(matched)}")

    def sort_arts(arts, bset):
        def sk(a):
            ab = a.base_buffs
            cnt = sum(1 for bb in bset if bb in ab)
            val = sum(ab[bb] for bb in bset if bb in ab)
            return -cnt, -val
        return sorted(arts, key=sk)

    sort_start = time.time()
    sorted_m = sort_arts(matched, bset)
    sort_time = time.time() - sort_start
    print(f"[DEBUG] Сортировка артефактов: {sort_time:.3f} сек")
    
    total_time = time.time() - start_time
    print(f"[DEBUG] Общее время find_artifacts_by_buffs: {total_time:.3f} сек")
    return sorted_m

def calculate_total_buffs(arts):
    start_time = time.time()
    tb = defaultdict(float)
    for a in arts:
        for k, v in a.calculate_buffs().items():
            tb[k] += v
    
    total_time = time.time() - start_time
    if total_time > 0.001:  # Показываем только если время больше 1мс
        print(f"[DEBUG] calculate_total_buffs для {len(arts)} артефактов: {total_time:.6f} сек")
    return tb

def meets_required_buffs_with_tolerance(total_buffs, required_buffs, tolerance=0.02):
    start_time = time.time()
    for buff, req in required_buffs.items():
        if req == '*':
            if buff not in total_buffs:
                total_time = time.time() - start_time
                if total_time > 0.001:  # Показываем только если время больше 1мс
                    print(f"[DEBUG] meets_required_buffs_with_tolerance: {total_time:.6f} сек (не прошло)")
                return False
        elif isinstance(req, str) and req.startswith('>'):
            try:
                need = float(req[1:])
                if total_buffs.get(buff, 0) < need:
                    total_time = time.time() - start_time
                    if total_time > 0.001:  # Показываем только если время больше 1мс
                        print(f"[DEBUG] meets_required_buffs_with_tolerance: {total_time:.6f} сек (не прошло)")
                    return False
            except ValueError:
                raise ValueError(f"Invalid value for buff {buff}: {req}")
        else:
            try:
                val = float(req)
                actual = total_buffs.get(buff, 0)
                if not (val * (1 - tolerance) <= actual <= val * (1 + tolerance)):
                    total_time = time.time() - start_time
                    if total_time > 0.001:  # Показываем только если время больше 1мс
                        print(f"[DEBUG] meets_required_buffs_with_tolerance: {total_time:.6f} сек (не прошло)")
                    return False
            except ValueError:
                raise ValueError(f"Invalid value for buff {buff}: {req}")
    
    total_time = time.time() - start_time
    if total_time > 0.001:  # Показываем только если время больше 1мс
        print(f"[DEBUG] meets_required_buffs_with_tolerance: {total_time:.6f} сек (прошло)")
    return True

def check_and_log(combo, params_list, optimal_combinations, required_buffs):
    adjusted = []
    user_artifacts_in_combination = set()

    for art, (q, p) in zip(combo, params_list):
        if art.is_user_artifact:
            if art.name in user_artifacts_in_combination:
                return True
            user_artifacts_in_combination.add(art.name)
            new_art = Artifact(
                art.name,
                art.base_buffs,
                art.debuffs,
                art.quality,  # Используем исходное качество пользовательского артефакта
                art.potential,  # Используем исходный потенциал пользовательского артефакта
                art.additional_features,
                is_user_artifact=True
            )
        else:
            new_art = Artifact(
                art.name,
                art.base_buffs,
                art.debuffs,
                q,
                p,
                art.additional_features,
                is_user_artifact=False
            )
        adjusted.append(new_art)

    tb = calculate_total_buffs(adjusted)
    if meets_required_buffs_with_tolerance(tb, required_buffs, tolerance=0.02):
        c = Container(name=name, capacity=max_slots, protection=protection)
        for a in adjusted:
            c.add_artifact(a)
        optimal_combinations.append((adjusted, tb))
        return False
    return True

def optimize_artifact_combinations(
    artifacts,
    required_buffs,
    max_slots,
    min_quality,
    max_quality,
    max_buffs,  # Новый параметр
    iteration_limit=5000000
):
    start_time = time.time()
    print(f"[DEBUG] Начало optimize_artifact_combinations: {time.strftime('%H:%M:%S')}")
    
    global search_counter
    search_counter += 1
    log_file = f"search_{search_counter}.txt"
    
    # Измеряем время создания комбинаций
    combo_start = time.time()
    combos = combinations_with_replacement(artifacts, max_slots)
    combo_time = time.time() - combo_start
    print(f"[DEBUG] Создание комбинаций: {combo_time:.3f} сек")
    
    total_comb = 0
    optimal_combinations = []
    iteration_counter = 0

    # Определяем необходимость использования максимальных параметров
    use_max_params = len(max_buffs) > 0
    print(f"[DEBUG] Использование max параметров: {use_max_params}")

    # Логирование этапа перебора
    with open(log_file, "w", encoding="utf-8") as f:
        f.write("ЭТАП ПЕРЕБОРА\n")

    # Измеряем время основного цикла
    main_loop_start = time.time()
    max_params_time = 0
    standard_loop_time = 0
    check_time = 0
    
    with tqdm(desc="Overall progress") as bar:
        for combo in combos:
            combo_check_start = time.time()
            
            # Обработка комбинаций с требованием максимизации
            if use_max_params:
                max_params_start = time.time()
                adjusted = []
                user_artifacts_in_combination = set()
                valid = True

                for art in combo:
                    if art.is_user_artifact:
                        if art.name in user_artifacts_in_combination:
                            valid = False
                            break
                        user_artifacts_in_combination.add(art.name)
                        # Сохраняем оригинальные параметры пользовательского артефакта
                        new_art = Artifact(
                            art.name,
                            art.base_buffs,
                            art.debuffs,
                            art.quality,
                            art.potential,
                            art.additional_features,
                            is_user_artifact=True
                        )
                    else:
                        # Устанавливаем максимальные параметры
                        new_art = Artifact(
                            art.name,
                            art.base_buffs,
                            art.debuffs,
                            max_quality,
                            15,  # Максимальный потенциал
                            art.additional_features,
                            is_user_artifact=False
                        )
                    adjusted.append(new_art)

                if valid:
                    tb = calculate_total_buffs(adjusted)
                    if meets_required_buffs_with_tolerance(tb, required_buffs, tolerance=0.02):
                        optimal_combinations.append((adjusted, tb))

                max_params_time += time.time() - max_params_start
                bar.update(1)
                total_comb += 1
                continue  # Пропускаем стандартный перебор

            # Стандартный перебор параметров (только если нет max-параметров)
            standard_start = time.time()
            params_list = []
            for art in combo:
                if art.is_user_artifact:
                    params_list.append((int(art.quality), int(art.potential)))
                else:
                    params_list.append((min_quality, 5))

            while True:
                done = True
                for i in range(len(combo)):
                    a = combo[i]
                    if a.is_user_artifact:
                        continue
                    q, p = params_list[i]
                    if q != max_quality or p != 15:
                        done = False
                        break
                if done:
                    break

                for i in range(len(combo)):
                    a = combo[i]
                    q, p = params_list[i]
                    if a.is_user_artifact:
                        continue
                    if q < 106:
                        params_list[i] = (q + 1, p)
                        iteration_counter += 1
                        if iteration_counter >= iteration_limit:
                            print("Достигнут лимит итераций.")
                            break
                        if not check_and_log(combo, params_list, optimal_combinations, required_buffs):
                            break
                    elif q >= 106 and q < max_quality and p < 15:
                        new_p = min(p + 5, 15)
                        params_list[i] = (q, new_p)
                        iteration_counter += 1
                        if iteration_counter >= iteration_limit:
                            print("Достигнут лимит итераций.")
                            break
                        if not check_and_log(combo, params_list, optimal_combinations, required_buffs):
                            break
                    elif q < max_quality and p == 15:
                        params_list[i] = (q + 1, p)
                        iteration_counter += 1
                        if iteration_counter >= iteration_limit:
                            print("Достигнут лимит итераций.")
                            break
                        if not check_and_log(combo, params_list, optimal_combinations, required_buffs):
                            break
                bar.update(1)
                total_comb += 1
                
                if iteration_counter >= iteration_limit:
                    break
            
            standard_loop_time += time.time() - standard_start
            check_time += time.time() - combo_check_start

    main_loop_time = time.time() - main_loop_start
    print(f"[DEBUG] Основной цикл: {main_loop_time:.3f} сек")
    print(f"[DEBUG] Время max параметров: {max_params_time:.3f} сек")
    print(f"[DEBUG] Время стандартного цикла: {standard_loop_time:.3f} сек")
    print(f"[DEBUG] Время проверок: {check_time:.3f} сек")

    # Логирование и возврат результатов
    log_start = time.time()
    with open(log_file, "a", encoding="utf-8") as f:
        f.write("\nВАЛИДНЫЕ СБОРКИ\n")
        for idx, (combo_data, _) in enumerate(optimal_combinations, 1):
            artifacts_names = [art.name for art in combo_data]
            qualities = [art.quality for art in combo_data]
            potentials = [art.potential for art in combo_data]
            f.write(f"{idx}. комбинация №{idx}: {artifacts_names}, {qualities}, {potentials}\n")
    
    log_time = time.time() - log_start
    print(f"[DEBUG] Логирование результатов: {log_time:.3f} сек")

    total_time = time.time() - start_time
    print(f"[DEBUG] Общее время optimize_artifact_combinations: {total_time:.3f} сек")
    print("Общее количество найденных комбинаций:", len(optimal_combinations))
    return optimal_combinations

def check_debuff_limits(container, max_allowed_debuffs):
    start_time = time.time()
    try:
        tdb = container.calculate_total_debuffs()
        tdb["Холод"] = sum(a.calculate_debuffs().get("Холод", 0) for a in container.artifacts)
        for db, lim in max_allowed_debuffs.items():
            if tdb.get(db, 0) > lim:
                total_time = time.time() - start_time
                if total_time > 0.001:  # Показываем только если время больше 1мс
                    print(f"[DEBUG] check_debuff_limits: {total_time:.6f} сек (не прошло)")
                return False
        
        total_time = time.time() - start_time
        if total_time > 0.001:  # Показываем только если время больше 1мс
            print(f"[DEBUG] check_debuff_limits: {total_time:.6f} сек (прошло)")
        return True
    except:
        total_time = time.time() - start_time
        if total_time > 0.001:  # Показываем только если время больше 1мс
            print(f"[DEBUG] check_debuff_limits: {total_time:.6f} сек (ошибка)")
        return False

def get_counterartifacts_for_debuffs(all_artifacts, debuffs_to_mitigate):
    """
    Возвращает список артефактов, которые могут компенсировать указанные дебаффы.
    """
    counterartifacts = []
    for art in all_artifacts:
        # Проверяем, может ли артефакт компенсировать хотя бы один из дебаффов
        if any(d in art.base_buffs and art.base_buffs[d] < 0 for d in debuffs_to_mitigate):
            counterartifacts.append(art)
    return counterartifacts

def find_counterartifact_for_debuff(container, all_artifacts, debuffs_to_mitigate):
    """
    Находит контрартефакт, который компенсирует избыточные дебаффы.
    Оптимизированная версия с кэшированием.
    """
    start_time = time.time()
    
    # Создаем ключ для кэша
    cache_key = tuple(sorted(debuffs_to_mitigate.items()))
    
    # Проверяем кэш
    if cache_key in counterartifact_cache:
        print(f"[DEBUG] Найден в кэше контрартефакт для {len(debuffs_to_mitigate)} дебаффов")
        cache_time = time.time() - start_time
        print(f"[DEBUG] Время поиска в кэше: {cache_time:.6f} сек")
        return counterartifact_cache[cache_key]
    
    # Получаем список контрартефактов для дебаффов сборки
    get_start = time.time()
    counterartifacts = get_counterartifacts_for_debuffs(all_artifacts, debuffs_to_mitigate)
    get_time = time.time() - get_start
    print(f"[DEBUG] Получение списка контрартефактов: {get_time:.6f} сек, найдено: {len(counterartifacts)}")

    # Сортируем по приоритету: сначала контрартефакты, затем по качеству и потенциалу
    sort_start = time.time()
    counterartifacts.sort(key=lambda x: (not x.is_counterartifact, -x.quality, -x.potential))
    sort_time = time.time() - sort_start
    print(f"[DEBUG] Сортировка контрартефактов: {sort_time:.6f} сек")
    
    # Удаляем ненужную запись в файл
    # with open('output.txt', 'w', encoding='utf-8') as file:
    #     for artifact in counterartifacts:
    #         file.write(f"{artifact}\n")
    
    # Перебираем контрартефакты и ищем подходящий
    search_start = time.time()
    best_artifact = None
    best_score = float('inf')
    
    for art in counterartifacts:
        if art.is_counterartifact:
            # Для контрартефактов используем их исходные значения качества и потенциала
            test_a = Artifact(
                art.name,
                art.base_buffs,
                art.debuffs,
                art.quality,
                art.potential,
                art.additional_features,
                is_user_artifact=art.is_user_artifact,
                is_counterartifact=art.is_counterartifact
            )
            tb = test_a.calculate_buffs()
            good = True
            total_compensation = 0
            for needed_db, needed_val in debuffs_to_mitigate.items():
                actual = tb.get(needed_db, 0)
                if actual < 0 and abs(actual) >= needed_val:
                    total_compensation += abs(actual)
                else:
                    good = False
                    break
            
            if good:
                # Выбираем артефакт с лучшим соотношением компенсации
                score = art.quality + art.potential * 2  # Простая эвристика
                if score < best_score:
                    best_score = score
                    best_artifact = test_a
        else:
            # Для не контрартефактов используем оптимизированный перебор
            # Начинаем с максимальных значений для быстрого поиска
            for q in range(150, 99, -1):  # Обратный порядок
                for p in range(15, -1, -5):  # Обратный порядок
                    test_a = Artifact(
                        art.name,
                        art.base_buffs,
                        art.debuffs,
                        q,
                        p,
                        art.additional_features,
                        is_user_artifact=art.is_user_artifact,
                        is_counterartifact=art.is_counterartifact
                    )
                    tb = test_a.calculate_buffs()
                    good = True
                    total_compensation = 0
                    for needed_db, needed_val in debuffs_to_mitigate.items():
                        actual = tb.get(needed_db, 0)
                        if actual < 0 and abs(actual) >= needed_val:
                            total_compensation += abs(actual)
                        else:
                            good = False
                            break
                    
                    if good:
                        # Выбираем артефакт с лучшим соотношением компенсации
                        score = q + p * 2  # Простая эвристика
                        if score < best_score:
                            best_score = score
                            best_artifact = test_a
                        break  # Нашли подходящий артефакт, переходим к следующему
    
    search_time = time.time() - search_start
    print(f"[DEBUG] Поиск контрартефакта: {search_time:.6f} сек")
    
    # Сохраняем результат в кэш
    if best_artifact:
        counterartifact_cache[cache_key] = best_artifact
        print(f"[DEBUG] Контрартефакт найден и сохранен в кэш")
    else:
        counterartifact_cache[cache_key] = None
        print(f"[DEBUG] Контрартефакт не найден, сохранен None в кэш")
    
    total_time = time.time() - start_time
    print(f"[DEBUG] Общее время find_counterartifact_for_debuff: {total_time:.6f} сек")
    return best_artifact

def find_optimal_combination_with_counterartifact(
    artifacts,
    required_buffs,
    max_allowed_debuffs,
    max_slots,
    min_quality,
    max_quality,
    max_buffs,
):
    """
    Находит оптимальные комбинации артефактов с учетом контрартефактов.
    """
    start_time = time.time()
    print(f"[DEBUG] Начало find_optimal_combination_with_counterartifact: {time.strftime('%H:%M:%S')}")
    
    # Находим артефакты, которые могут дать нужные баффы
    find_start = time.time()
    matching_artifacts = find_artifacts_by_buffs(artifacts, required_buffs, max_buffs)
    find_time = time.time() - find_start
    print(f"[DEBUG] Поиск подходящих артефактов: {find_time:.3f} сек, найдено: {len(matching_artifacts)}")
    
    found_valid = False
    final_valid = []
    
    def analyze_combinations(current_slots, use_counterartifacts=False):
        """Функция для анализа комбинаций артефактов."""
        print(f"[DEBUG] Анализ комбинаций для {current_slots} слотов, use_counterartifacts={use_counterartifacts}")
        analyze_start = time.time()
        
        combos = optimize_artifact_combinations(
            matching_artifacts,
            required_buffs,
            current_slots,
            min_quality,
            max_quality,
            max_buffs
        )
        
        if not combos:
            print(f"Нет подходящих артефактов для {current_slots} слотов.")
            return
        
        # Сортировка комбинаций при наличии max_buffs
        sort_start = time.time()
        if max_buffs:
            combos = sorted(
                combos,
                key=lambda x: sum(x[1].get(b, 0) for b in max_buffs),
                reverse=True
            )[:10000]
        sort_time = time.time() - sort_start
        print(f"[DEBUG] Сортировка комбинаций: {sort_time:.3f} сек")
        
        counterartifacts_cache = {}
        container_check_time = 0
        counterartifact_search_time = 0
        
        for combination, buffs in tqdm(combos, desc=f"Анализ {current_slots} слотов"):
            # Создаем контейнер с текущей комбинацией
            c = Container(name=name, capacity=max_slots, protection=protection)
            for a in combination:
                c.add_artifact(a)
            
            # Первичная проверка без контрартефактов
            check_start = time.time()
            if check_debuff_limits(c, max_allowed_debuffs):
                final_valid.append(c)
                found_valid = True
                container_check_time += time.time() - check_start
                continue
            container_check_time += time.time() - check_start
            
            # Поиск контрартефактов только если есть свободные слоты и разрешено использование контрартефактов
            if use_counterartifacts and len(combination) < max_slots:
                counter_start = time.time()
                tdb = c.calculate_total_debuffs()
                tdb["Холод"] = sum(a.calculate_debuffs().get("Холод", 0) for a in c.artifacts)
                to_mitigate = {}
                
                # Определяем превышенные дебаффы
                for db, lim in max_allowed_debuffs.items():
                    eff = tdb.get(db, 0)
                    if eff > lim:
                        if db == "Холод":
                            needed = eff - lim
                        else:
                            needed = (eff - lim) / (1 - protection / 100)
                        to_mitigate[db] = needed
                
                if to_mitigate:
                    # Быстрая проверка возможности компенсации
                    fast_check_start = time.time()
                    if can_mitigate_debuffs_fast(artifacts, to_mitigate):
                        fast_check_time = time.time() - fast_check_start
                        
                        cache_key = tuple(sorted(to_mitigate.keys()))
                        if cache_key not in counterartifacts_cache:
                            counterartifacts_cache[cache_key] = [
                                art for art in artifacts 
                                if any(d in art.base_buffs and art.base_buffs[d] < 0 for d in to_mitigate)
                            ]
                        
                        cnt = find_counterartifact_for_debuff(c, counterartifacts_cache[cache_key], to_mitigate)
                        if cnt and len(c.artifacts) < max_slots:
                            c.add_artifact(cnt)
                            if check_debuff_limits(c, max_allowed_debuffs):
                                final_valid.append(c)
                                found_valid = True
                    else:
                        fast_check_time = time.time() - fast_check_start
                        print(f"[DEBUG] Быстрая проверка компенсации: {fast_check_time:.6f} сек (невозможно)")
                        # Пропускаем детальный поиск, так как компенсация невозможна
                
                counterartifact_search_time += time.time() - counter_start
        
        analyze_time = time.time() - analyze_start
        print(f"[DEBUG] Анализ {current_slots} слотов: {analyze_time:.3f} сек")
        print(f"[DEBUG] Время проверки контейнеров: {container_check_time:.3f} сек")
        print(f"[DEBUG] Время поиска контрартефактов: {counterartifact_search_time:.3f} сек")
    
    if protection < 85:
        # Анализ максимального количества слотов без контрартефактов
        analyze_combinations(max_slots, use_counterartifacts=False)
        
        # Анализ максимального количества слотов минус один с контрартефактами
        analyze_combinations(max_slots - 1, use_counterartifacts=True)
    else:
        # Анализ максимального количества слотов без контрартефактов
        analyze_combinations(max_slots, use_counterartifacts=False)
    
    # Выводим общий пул валидных сборок в файл final_valid.txt
    log_start = time.time()
    with open('final_valid.txt', 'w', encoding="utf-8") as f:
        for idx, c in enumerate(final_valid, 1):
            artifacts_info = []
            for art in c.artifacts:
                artifacts_info.append(f"'{art.name}'")
            qualities = [str(art.quality) for art in c.artifacts]
            potentials = [str(art.potential) for art in c.artifacts]
            
            line = (f"{idx}. комбинация №{idx}: [{', '.join(artifacts_info)}], "
                    f"[{', '.join(qualities)}], [{', '.join(potentials)}]\n")
            f.write(line)
    
    log_time = time.time() - log_start
    print(f"[DEBUG] Логирование final_valid: {log_time:.3f} сек")
    
    if final_valid:
        # Если есть max_buffs, фильтруем по максимальным значениям с учетом приоритета
        filter_start = time.time()
        if max_buffs:
            # Создаем словарь максимальных значений баффов
            max_buffs_values = {}
            for b in max_buffs:
                mv = max(c.calculate_total_buffs().get(b, 0) for c in final_valid)
                max_buffs_values[b] = mv

            # Функция для вычисления расстояния до идеальной точки
            def distance_to_ideal(container):
                total_distance = 0.0
                for b in max_buffs:
                    buff_value = container.calculate_total_buffs().get(b, 0)
                    max_value = max_buffs_values.get(b, 1)  # Используем 1, чтобы избежать деления на ноль
                    normalized_value = buff_value / max_value if max_value > 0 else 0
                    # Вычисляем евклидово расстояние до идеальной точки (где все значения равны 1)
                    total_distance += (1 - normalized_value) ** 2
                return math.sqrt(total_distance)

            # Сортируем сборки по расстоянию до идеальной точки в порядке возрастания
            filtered = final_valid[:]
            filtered.sort(key=distance_to_ideal)

        else:
            filtered = final_valid

        # Сортируем по количеству пользовательских артефактов (убывание)
        def user_artifact_count(container):
            return sum(1 for art in container.artifacts if art.is_user_artifact)
        filtered.sort(key=user_artifact_count, reverse=True)

        # Выводим общий пул валидных сборок в файл filtered.txt
        with open('filtered.txt', 'w', encoding="utf-8") as f:
            for idx, c in enumerate(filtered, 1):
                artifacts_info = []
                for art in c.artifacts:
                    artifacts_info.append(f"'{art.name}'")
                qualities = [str(art.quality) for art in c.artifacts]
                potentials = [str(art.potential) for art in c.artifacts]
                
                line = (f"{idx}. комбинация №{idx}: [{', '.join(artifacts_info)}], "
                        f"[{', '.join(qualities)}], [{', '.join(potentials)}]\n")
                f.write(line)        
        
        unique_containers = []
        comboset = set()
        for cc in filtered:
            comb_names = tuple(sorted(a.name for a in cc.artifacts))
            if comb_names not in comboset:
                comboset.add(comb_names)
                unique_containers.append(cc)
            if len(unique_containers) == 10:
                break
        
        filter_time = time.time() - filter_start
        print(f"[DEBUG] Фильтрация и сортировка результатов: {filter_time:.3f} сек")
        
        # Вывод результатов
        print("\nЛучшие комбинации:")
        for idx, cc in enumerate(unique_containers[:10], 1):
            print(f"\nКомбинация #{idx}:")
            for art in cc.artifacts:
                print(f"  {art.name} (Качество: {art.quality}%, Потенциал: {art.potential})")
            print("Суммарные баффы:", {k: round(v, 2) for k, v in cc.calculate_total_buffs().items()})
            print("Суммарные дебаффы:", {k: round(v, 2) for k, v in cc.calculate_total_debuffs().items()})
        
        total_time = time.time() - start_time
        print(f"[DEBUG] Общее время find_optimal_combination_with_counterartifact: {total_time:.3f} сек")
        return unique_containers
    
    print("Не найдено подходящих комбинаций даже с контрартефактами.")
    total_time = time.time() - start_time
    print(f"[DEBUG] Общее время find_optimal_combination_with_counterartifact: {total_time:.3f} сек")
    return None

# Глобальные переменные
max_allowed_debuffs = {
    "Биологическое заражение": 0.5,
    "Радиация": 0.5,
    "Пси-излучение": 1.5,
    "Температура": 0.5,
    "Холод": 1.0
}
max_slots = 0
name = ""
protection = 0

# Класс ArtifactOptimizerApp
class ArtifactOptimizerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ArtifactOptimizer v2.7 by Gagutuun")

        # Загружаем кэш контрартефактов при старте
        load_counterartifact_cache()

        self.artifacts = []
        self.user_artifacts = []
        self.load_artifact_data()  # Загружаем артефакты из файла

        self.buffs = self.get_all_buffs()
        self.selected_buffs = []
        self.default_debuff_limits = {
            "Биологическое заражение": 0.5,
            "Радиация": 0.5,
            "Пси-излучение": 1.5,
            "Температура": 0.5,
            "Холод": 1.0
        }
        self.additional_debuffs = []
        
        self.create_widgets()  # Создаем интерфейс
        self.load_user_artifacts()  # Загружаем пользовательские артефакты после создания интерфейса
        
        # Обновляем информацию о кэше после создания интерфейса
        self.update_cache_info()

    def load_artifact_data(self):
        """Загружает данные артефактов из кэша или предлагает ручную загрузку"""
        if STALCRAFT_LOADER_AVAILABLE:
            try:
                # Проверяем наличие кэша
                cache_file = "artifacts_cache.json"
                if os.path.exists(cache_file):
                    # Загружаем существующий кэш
                    from stalcraft_data_loader import load_cached_artifacts
                    artifacts_data = load_cached_artifacts(cache_file)
                    
                    if artifacts_data:
                        # Конвертируем данные в объекты Artifact
                        self.artifacts = []
                        for artifact_data in artifacts_data:
                            try:
                                artifact = Artifact(
                                    name=artifact_data["name"],
                                    buffs=artifact_data["buffs"],
                                    debuffs=artifact_data["debuffs"],
                                    quality=artifact_data["quality"],
                                    potential=artifact_data["potential"],
                                    additional_features=artifact_data["additional_features"],
                                    is_user_artifact=False
                                )
                                self.artifacts.append(artifact)
                            except Exception as e:
                                print(f"Ошибка при создании артефакта {artifact_data.get('name', 'Unknown')}: {e}")
                                continue
                        
                        self.buffs = self.get_all_buffs()
                        messagebox.showinfo(
                            "Загрузка данных",
                            f"Загружено {len(self.artifacts)} артефактов из кэша.\n"
                            f"Используйте кнопку 'Проверить обновления' для проверки новых данных."
                        )
                        return
                    else:
                        # Кэш поврежден
                        messagebox.showwarning(
                            "Поврежденный кэш",
                            "Файл кэша поврежден. Выберите файл вручную или проверьте обновления."
                        )
                        self.load_artifact_data_manual()
                        return
                else:
                    # Кэш не найден
                    result = messagebox.askyesno(
                        "Кэш не найден",
                        "Файл кэша не найден.\n\n"
                        "Хотите загрузить данные из репозитория?\n"
                        "(Это может занять некоторое время)"
                    )
                    
                    if result:
                        self.check_for_updates()
                    else:
                        self.load_artifact_data_manual()
                        return
                        
            except Exception as e:
                messagebox.showerror("Ошибка", f"Ошибка при загрузке данных: {e}")
                self.load_artifact_data_manual()
        else:
            # Модуль недоступен, используем ручную загрузку
            self.load_artifact_data_manual()

    def check_for_updates(self):
        """Проверяет наличие обновлений данных артефактов"""
        if not STALCRAFT_LOADER_AVAILABLE:
            messagebox.showerror("Ошибка", "Модуль stalcraft_data_loader недоступен.")
            return
        
        try:
            # Показываем сообщение о проверке обновлений
            self.root.config(cursor="wait")
            self.root.update()
            
            # Проверяем обновления
            from stalcraft_data_loader import auto_update_artifacts
            artifacts_data, message = auto_update_artifacts()
            
            self.root.config(cursor="")
            
            if artifacts_data:
                # Конвертируем данные в объекты Artifact
                self.artifacts = []
                for artifact_data in artifacts_data:
                    try:
                        artifact = Artifact(
                            name=artifact_data["name"],
                            buffs=artifact_data["buffs"],
                            debuffs=artifact_data["debuffs"],
                            quality=artifact_data["quality"],
                            potential=artifact_data["potential"],
                            additional_features=artifact_data["additional_features"],
                            is_user_artifact=False
                        )
                        self.artifacts.append(artifact)
                    except Exception as e:
                        print(f"Ошибка при создании артефакта {artifact_data.get('name', 'Unknown')}: {e}")
                        continue
                
                # Показываем результат
                if isinstance(message, list):
                    # Есть изменения
                    changes_text = "\n".join(message[:10])  # Показываем первые 10 изменений
                    if len(message) > 10:
                        changes_text += f"\n... и еще {len(message) - 10} изменений"
                    
                    result = messagebox.askyesno(
                        "Обновления найдены",
                        f"Найдены изменения в данных артефактов:\n\n{changes_text}\n\n"
                        f"Старый файл сохранен как архив.\n"
                        f"Загружено {len(self.artifacts)} артефактов.\n\n"
                        f"Продолжить работу с обновленными данными?"
                    )
                    
                    if not result:
                        # Пользователь отказался, загружаем старый файл
                        self.load_artifact_data_manual()
                        return
                else:
                    # Нет изменений или первая загрузка
                    messagebox.showinfo(
                        "Проверка обновлений",
                        f"{message}\nЗагружено {len(self.artifacts)} артефактов."
                    )
                
                # Обновляем список баффов
                self.buffs = self.get_all_buffs()
                return
                
            else:
                # Ошибка при загрузке
                if "интернет" in message.lower():
                    result = messagebox.askyesno(
                        "Нет интернет-соединения",
                        f"{message}\n\nХотите выбрать файл вручную?"
                    )
                    if result:
                        self.load_artifact_data_manual()
                    else:
                        self.root.destroy()
                else:
                    messagebox.showerror("Ошибка загрузки", message)
                    self.load_artifact_data_manual()
                    
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при проверке обновлений: {e}")
            self.load_artifact_data_manual()

    def load_artifact_data_manual(self):
        """Ручная загрузка файла с артефактами"""
        filepath = filedialog.askopenfilename(
            title="Выберите файл с артефактами",
            filetypes=(("JSON files", "*.json"),)
        )
        if filepath:
            try:
                with open(filepath, 'r', encoding='utf-8') as file:
                    data = json.load(file)
                    self.artifacts = [Artifact(**d, is_user_artifact=False) for d in data]
                self.buffs = self.get_all_buffs()
                messagebox.showinfo("Успех", f"Загружено {len(self.artifacts)} артефактов из файла.")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Ошибка при загрузке файла: {e}")
                self.root.destroy()
        else:
            messagebox.showerror("Ошибка", "Файл артефактов не выбран.")
            self.root.destroy()

    def load_user_artifacts(self):
        if not os.path.exists("user_artifacts.json"):
            with open("user_artifacts.json", "w", encoding="utf-8") as file:
                json.dump([], file)
        else:
            with open("user_artifacts.json", "r", encoding="utf-8") as file:
                data = json.load(file)
                self.user_artifacts = []
                for d in data:
                    # Убеждаемся, что is_user_artifact установлен в True для пользовательских артефактов
                    d['is_user_artifact'] = True
                    self.user_artifacts.append(Artifact(**d))
            self.update_user_artifact_listbox()  # Обновляем список в интерфейсе

    def update_user_artifact_listbox(self):
        """Обновляет список пользовательских артефактов в интерфейсе."""
        self.user_artifact_listbox.delete(0, tk.END)  # Очищаем текущий список
        for i, artifact in enumerate(self.user_artifacts):
            self.user_artifact_listbox.insert(tk.END, str(artifact))  # Добавляем каждый артефакт
            # Применяем зеленый цвет к пользовательским артефактам
            self.user_artifact_listbox.itemconfig(i, fg="green")

    def save_user_artifacts(self):
        with open("user_artifacts.json", "w", encoding="utf-8") as file:
            json.dump([art.to_dict() for art in self.user_artifacts], file, ensure_ascii=False, indent=4)

    def get_all_buffs(self):
        s = set()
        for a in self.artifacts:
            s.update(a.base_buffs.keys())
        return sorted(list(s))

    def clear_counterartifact_cache(self):
        """Очищает кэш контрартефактов."""
        global counterartifact_cache
        counterartifact_cache.clear()
        if os.path.exists('counterartifact_cache.pkl'):
            os.remove('counterartifact_cache.pkl')
        self.update_cache_info()
        messagebox.showinfo("Кэш очищен", "Кэш контрартефактов очищен.")

    def save_counterartifact_cache_manual(self):
        """Ручное сохранение кэша контрартефактов."""
        save_counterartifact_cache()
        self.update_cache_info()
        messagebox.showinfo("Кэш сохранен", f"Кэш контрартефактов сохранен: {len(counterartifact_cache)} записей")

    def update_cache_info(self):
        """Обновляет информацию о кэше в интерфейсе."""
        if hasattr(self, 'cache_info_label'):
            self.cache_info_label.config(text=f"Кэш контрартефактов: {len(counterartifact_cache)} записей")

    def create_widgets(self):
        buff_frame = ttk.LabelFrame(self.root, text="Выбор баффов")
        buff_frame.grid(row=0, column=0, padx=10, pady=10, sticky="ew")

        # Добавляем кнопку для проверки обновлений
        if STALCRAFT_LOADER_AVAILABLE:
            check_updates_button = ttk.Button(buff_frame, text="Проверить обновления", command=self.check_for_updates)
            check_updates_button.grid(row=0, column=6, padx=5, pady=5)

        # Добавляем кнопки для управления кэшем
        cache_frame = ttk.Frame(buff_frame)
        cache_frame.grid(row=0, column=7, padx=5, pady=5)
        
        clear_cache_button = ttk.Button(cache_frame, text="Очистить кэш", command=self.clear_counterartifact_cache)
        clear_cache_button.pack(side=tk.LEFT, padx=2)
        
        save_cache_button = ttk.Button(cache_frame, text="Сохранить кэш", command=self.save_counterartifact_cache_manual)
        save_cache_button.pack(side=tk.LEFT, padx=2)

        ttk.Label(buff_frame, text="Бафф:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.buff_combobox = ttk.Combobox(buff_frame, values=self.buffs)
        self.buff_combobox.grid(row=0, column=1, padx=5, pady=5)
        self.buff_combobox.bind('<KeyRelease>', self.update_combobox)

        ttk.Label(buff_frame, text="Значение:").grid(row=0, column=2, padx=5, pady=5, sticky="e")
        self.buff_value_entry = ttk.Entry(buff_frame)
        self.buff_value_entry.grid(row=0, column=3, padx=5, pady=5)

        add_buff_button = ttk.Button(buff_frame, text="Добавить", command=self.add_buff)
        add_buff_button.grid(row=0, column=4, padx=5, pady=5)
        clear_buff_button = ttk.Button(buff_frame, text="Очистить", command=self.clear_buffs)
        clear_buff_button.grid(row=0, column=5, padx=5, pady=5)

        self.buff_listbox = tk.Listbox(buff_frame, height=5)
        self.buff_listbox.grid(row=1, column=0, columnspan=8, padx=5, pady=5, sticky="ew")

        # Добавляем информацию о кэше
        cache_info_label = ttk.Label(buff_frame, text=f"Кэш контрартефактов: {len(counterartifact_cache)} записей")
        cache_info_label.grid(row=2, column=0, columnspan=8, padx=5, pady=2)
        self.cache_info_label = cache_info_label  # Сохраняем ссылку для обновления

        container_frame = ttk.LabelFrame(self.root, text="Параметры контейнера")
        container_frame.grid(row=1, column=0, padx=10, pady=10, sticky="ew")

        ttk.Label(container_frame, text="Кол-во слотов:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.container_capacity_entry = ttk.Entry(container_frame)
        self.container_capacity_entry.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(container_frame, text="Внутр. защита (%):").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        self.container_protection_entry = ttk.Entry(container_frame)
        self.container_protection_entry.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(container_frame, text="Мин. % сборки:").grid(row=2, column=0, padx=5, pady=5, sticky="e")
        self.min_quality_entry = ttk.Entry(container_frame)
        self.min_quality_entry.grid(row=2, column=1, padx=5, pady=5)

        ttk.Label(container_frame, text="Макс. % сборки:").grid(row=3, column=0, padx=5, pady=5, sticky="e")
        self.max_quality_entry = ttk.Entry(container_frame)
        self.max_quality_entry.grid(row=3, column=1, padx=5, pady=5)

        debuff_frame = ttk.LabelFrame(self.root, text="Дополнительные лимиты дебаффов")
        debuff_frame.grid(row=2, column=0, padx=10, pady=10, sticky="ew")

        ttk.Label(debuff_frame, text="Дебафф:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.debuff_combobox = ttk.Combobox(debuff_frame, values=list(self.default_debuff_limits.keys()))
        self.debuff_combobox.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(debuff_frame, text="Лимит:").grid(row=0, column=2, padx=5, pady=5, sticky="e")
        self.debuff_value_entry = ttk.Entry(debuff_frame)
        self.debuff_value_entry.grid(row=0, column=3, padx=5, pady=5)

        add_debuff_button = ttk.Button(debuff_frame, text="Добавить", command=self.add_debuff)
        add_debuff_button.grid(row=0, column=4, padx=5, pady=5)
        clear_debuff_button = ttk.Button(debuff_frame, text="Очистить", command=self.clear_debuffs)
        clear_debuff_button.grid(row=0, column=5, padx=5, pady=5)

        self.debuff_listbox = tk.Listbox(debuff_frame, height=5)
        self.debuff_listbox.grid(row=1, column=0, columnspan=6, padx=5, pady=5, sticky="ew")

        user_artifacts_frame = ttk.LabelFrame(self.root, text="Пользовательские артефакты")
        user_artifacts_frame.grid(row=3, column=0, padx=10, pady=10, sticky="ew")

        ttk.Label(user_artifacts_frame, text="Артефакт:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.user_artifact_combobox = ttk.Combobox(
            user_artifacts_frame,
            values=sorted([art.name for art in self.artifacts])
        )
        self.user_artifact_combobox.grid(row=0, column=1, padx=5, pady=5)
        self.user_artifact_combobox.bind('<<ComboboxSelected>>', self.update_additional_features)

        ttk.Label(user_artifacts_frame, text="Доп. характеристика 1:").grid(row=0, column=2, padx=5, pady=5, sticky="e")
        self.additional_feature1_combobox = ttk.Combobox(user_artifacts_frame, values=[], state='disabled')
        self.additional_feature1_combobox.grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(user_artifacts_frame, text="Доп. характеристика 2:").grid(row=0, column=4, padx=5, pady=5, sticky="e")
        self.additional_feature2_combobox = ttk.Combobox(user_artifacts_frame, values=[], state='disabled')
        self.additional_feature2_combobox.grid(row=0, column=5, padx=5, pady=5)

        ttk.Label(user_artifacts_frame, text="Доп. характеристика 3:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        self.additional_feature3_combobox = ttk.Combobox(user_artifacts_frame, values=[], state='disabled')
        self.additional_feature3_combobox.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(user_artifacts_frame, text="Качество (%):").grid(row=1, column=2, padx=5, pady=5, sticky="e")
        self.user_artifact_quality_entry = ttk.Entry(user_artifacts_frame)
        self.user_artifact_quality_entry.grid(row=1, column=3, padx=5, pady=5)
        self.user_artifact_quality_entry.bind('<KeyRelease>', self.update_additional_features_on_potential_change)

        ttk.Label(user_artifacts_frame, text="Потенциал:").grid(row=1, column=4, padx=5, pady=5, sticky="e")
        self.user_artifact_potential_entry = ttk.Entry(user_artifacts_frame)
        self.user_artifact_potential_entry.grid(row=1, column=5, padx=5, pady=5)
        self.user_artifact_potential_entry.bind('<KeyRelease>', self.update_additional_features_on_potential_change)

        self.is_counterartifact_var = tk.BooleanVar()
        self.is_counterartifact_checkbutton = ttk.Checkbutton(
            user_artifacts_frame,
            text="Является контрартефактом",
            variable=self.is_counterartifact_var
        )
        self.is_counterartifact_checkbutton.grid(row=2, column=2, padx=5, pady=5)

        add_user_artifact_button = ttk.Button(
            user_artifacts_frame,
            text="Добавить артефакт",
            command=self.add_user_artifact
        )
        add_user_artifact_button.grid(row=2, column=0, padx=5, pady=5)

        remove_user_artifact_button = ttk.Button(
            user_artifacts_frame,
            text="Удалить артефакт",
            command=self.remove_user_artifact
        )
        remove_user_artifact_button.grid(row=2, column=1, padx=5, pady=5)

        self.user_artifact_listbox = tk.Listbox(user_artifacts_frame, height=5)
        self.user_artifact_listbox.grid(row=3, column=0, columnspan=6, padx=5, pady=5, sticky="ew")

        action_frame = ttk.Frame(self.root)
        action_frame.grid(row=4, column=0, padx=10, pady=10, sticky="ew")

        start_button = ttk.Button(action_frame, text="Старт", command=self.start_optimization)
        start_button.grid(row=0, column=0, padx=5, pady=5)

        result_frame = ttk.LabelFrame(self.root, text="Результат")
        result_frame.grid(row=0, column=1, rowspan=5, padx=10, pady=10, sticky="nsew")

        self.tab_control = ttk.Notebook(result_frame)
        self.tab_control.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")

        self.root.grid_rowconfigure(5, weight=1)
        self.root.grid_columnconfigure(1, weight=1)
        result_frame.grid_rowconfigure(0, weight=5)
        result_frame.grid_columnconfigure(0, weight=1)
        user_artifacts_frame.grid_columnconfigure(1, weight=1)
        user_artifacts_frame.grid_columnconfigure(3, weight=1)
        user_artifacts_frame.grid_columnconfigure(5, weight=1)

    def clear_buffs(self):
        self.selected_buffs.clear()
        self.buff_listbox.delete(0, tk.END)

    def add_buff(self):
        buff = self.buff_combobox.get().strip()
        value = self.buff_value_entry.get().strip().lower() or "*"
        if not buff:
            messagebox.showerror("Ошибка ввода", "Бафф не может быть пустым.")
            return
        if value != 'max' and not value.startswith('>') and value != '*':
            try:
                float(value)
            except ValueError:
                messagebox.showerror("Ошибка ввода", "Значение баффа должно быть числом, 'max' или '*'.")
                return
        self.selected_buffs.append((buff, value))
        
        # Добавляем с цветом
        index = self.buff_listbox.size()
        self.buff_listbox.insert(tk.END, f"{buff}: {value}")
        # Применяем зеленый цвет к баффам
        self.buff_listbox.itemconfig(index, fg="#136e2f")
        
        self.buff_combobox.set("")
        self.buff_value_entry.delete(0, tk.END)

    def clear_debuffs(self):
        self.additional_debuffs.clear()
        self.debuff_listbox.delete(0, tk.END)

    def add_debuff(self):
        debuff = self.debuff_combobox.get().strip()
        val = self.debuff_value_entry.get().strip()
        if debuff and val:
            try:
                v = float(val)
                self.additional_debuffs.append((debuff, v))
                
                # Добавляем с цветом
                index = self.debuff_listbox.size()
                self.debuff_listbox.insert(tk.END, f"{debuff}: {v}")
                # Применяем красный цвет к дебаффам
                self.debuff_listbox.itemconfig(index, fg="#C15252")
                
                self.debuff_combobox.set("")
                self.debuff_value_entry.delete(0, tk.END)
            except:
                messagebox.showerror("Ошибка ввода", "Значение должно быть числом.")

    def update_combobox(self, event):
        val = event.widget.get()
        if val == '':
            self.buff_combobox['values'] = self.buffs
        else:
            data = [x for x in self.buffs if val.lower() in x.lower()]
            self.buff_combobox['values'] = data
            self.buff_combobox.event_generate('<Down>')

    def update_additional_features_on_potential_change(self, event):
        """Обновляет доступность дополнительных характеристик при изменении потенциала"""
        # Получаем значение потенциала из поля ввода
        potential_text = self.user_artifact_potential_entry.get().strip()
        if potential_text.isdigit():
            p = int(potential_text)
            # Активируем комбобоксы в зависимости от потенциала
            if p >= 5:
                self.additional_feature1_combobox.config(state='readonly')
            else:
                self.additional_feature1_combobox.config(state='disabled')
                
            if p >= 10:
                self.additional_feature2_combobox.config(state='readonly')
            else:
                self.additional_feature2_combobox.config(state='disabled')
                
            if p >= 15:
                self.additional_feature3_combobox.config(state='readonly')
            else:
                self.additional_feature3_combobox.config(state='disabled')
        else:
            # Если потенциал не введен или не является числом, деактивируем все комбобоксы
            self.additional_feature1_combobox.config(state='disabled')
            self.additional_feature2_combobox.config(state='disabled')
            self.additional_feature3_combobox.config(state='disabled')

    def update_additional_features(self, event):
        selected_artifact_name = self.user_artifact_combobox.get()
        artifact = next((art for art in self.artifacts if art.name == selected_artifact_name), None)
        if artifact:
            add_opts = list(artifact.additional_features.keys())
            self.additional_feature1_combobox['values'] = add_opts
            self.additional_feature2_combobox['values'] = add_opts
            self.additional_feature3_combobox['values'] = add_opts
            self.additional_feature1_combobox.set('')
            self.additional_feature2_combobox.set('')
            self.additional_feature3_combobox.set('')
            
            # Получаем значение потенциала из поля ввода
            potential_text = self.user_artifact_potential_entry.get().strip()
            if potential_text.isdigit():
                p = int(potential_text)
                # Активируем комбобоксы в зависимости от потенциала
                if p >= 5:
                    self.additional_feature1_combobox.config(state='readonly')
                else:
                    self.additional_feature1_combobox.config(state='disabled')
                    
                if p >= 10:
                    self.additional_feature2_combobox.config(state='readonly')
                else:
                    self.additional_feature2_combobox.config(state='disabled')
                    
                if p >= 15:
                    self.additional_feature3_combobox.config(state='readonly')
                else:
                    self.additional_feature3_combobox.config(state='disabled')
            else:
                # Если потенциал не введен, деактивируем все комбобоксы
                self.additional_feature1_combobox.config(state='disabled')
                self.additional_feature2_combobox.config(state='disabled')
                self.additional_feature3_combobox.config(state='disabled')
        else:
            self.additional_feature1_combobox.set('')
            self.additional_feature2_combobox.set('')
            self.additional_feature3_combobox.set('')
            self.additional_feature1_combobox['values'] = []
            self.additional_feature2_combobox['values'] = []
            self.additional_feature3_combobox['values'] = []
            self.additional_feature1_combobox.config(state='disabled')
            self.additional_feature2_combobox.config(state='disabled')
            self.additional_feature3_combobox.config(state='disabled')

    def add_user_artifact(self):
        art_name = self.user_artifact_combobox.get().strip()
        q = self.user_artifact_quality_entry.get().strip()
        p = self.user_artifact_potential_entry.get().strip()
        af1 = self.additional_feature1_combobox.get().strip()
        af2 = self.additional_feature2_combobox.get().strip()
        af3 = self.additional_feature3_combobox.get().strip()
        is_counterartifact = self.is_counterartifact_var.get()  # Получаем значение галочки

        if not art_name:
            messagebox.showerror("Ошибка ввода", "Артефакт не выбран.")
            return
        try:
            qf = float(q)
            if not (0 <= qf <= 150):
                raise ValueError
        except:
            messagebox.showerror("Ошибка ввода", "Качество должно быть числом 0..150.")
            return
        try:
            pf = int(p)
            if not (0 <= pf <= 15):
                raise ValueError
        except:
            messagebox.showerror("Ошибка ввода", "Потенциал должен быть целым 0..15.")
            return

        selected_art = next((a for a in self.artifacts if a.name == art_name), None)
        base_buffs = {}
        debuffs = {}
        if selected_art:
            base_buffs = selected_art.base_buffs.copy()
            debuffs = selected_art.debuffs.copy()

        add_feats = {}
        used = set()
        for feat in [af1, af2, af3]:
            if feat:
                if feat in used:
                    messagebox.showerror("Ошибка ввода", f"Доп. х-ка '{feat}' повторяется.")
                    return
                used.add(feat)
                if selected_art and feat in selected_art.additional_features:
                    add_feats[feat] = selected_art.additional_features[feat]
                else:
                    messagebox.showerror("Ошибка ввода", f"Доп. х-ка '{feat}' не найдена в '{art_name}'.")
                    return

        new_art = Artifact(
            name=art_name,
            buffs=base_buffs,
            debuffs=debuffs,
            quality=qf,
            potential=pf,
            additional_features=add_feats,
            is_user_artifact=True,
            is_counterartifact=is_counterartifact  # Учитываем галочку
        )
        s = str(new_art)
        self.user_artifacts.append(new_art)
        index = self.user_artifact_listbox.size()
        self.user_artifact_listbox.insert(tk.END, s)
        # Применяем зеленый цвет к пользовательским артефактам
        self.user_artifact_listbox.itemconfig(index, fg="green")
        self.user_artifact_combobox.set('')
        self.additional_feature1_combobox.set('')
        self.additional_feature2_combobox.set('')
        self.additional_feature3_combobox.set('')
        self.user_artifact_quality_entry.delete(0, tk.END)
        self.user_artifact_potential_entry.delete(0, tk.END)
        self.is_counterartifact_var.set(False)  # Сбрасываем галочку
        self.additional_feature1_combobox.config(state='disabled')
        self.additional_feature2_combobox.config(state='disabled')
        self.additional_feature3_combobox.config(state='disabled')
        self.save_user_artifacts()

    def remove_user_artifact(self):
        sel = self.user_artifact_listbox.curselection()
        if not sel:
            messagebox.showerror("Ошибка", "Выберите артефакт для удаления.")
            return
        for i in reversed(sel):
            self.user_artifact_listbox.delete(i)
            del self.user_artifacts[i]
        self.save_user_artifacts()

    def start_optimization(self):
        start_time = time.time()
        print(f"[DEBUG] Начало start_optimization: {time.strftime('%H:%M:%S')}")
        
        global protection, max_slots, name, min_quality, max_quality, max_allowed_debuffs
        try:
            
            user_limits = {debuff: value for debuff, value in self.additional_debuffs}
            
            name = "Default Container"
            max_slots = int(self.container_capacity_entry.get())
            protection = int(self.container_protection_entry.get())
            min_quality = int(self.min_quality_entry.get())
            max_quality = int(self.max_quality_entry.get())

            if not (100 <= min_quality <= 150):
                raise ValueError("Мин.процент сборки должен быть от 100 до 150.")
            if not (min_quality <= max_quality <= 150):
                raise ValueError("Макс.процент сборки должен быть >= мин.процент и <= 150.")

            max_allowed_debuffs.clear()
            for k, v in self.default_debuff_limits.items():
                max_allowed_debuffs[k] = v
            for deb, val in self.additional_debuffs:
                if deb in max_allowed_debuffs:
                    max_allowed_debuffs[deb] += val
                else:
                    max_allowed_debuffs[deb] = val

        except ValueError as e:
            messagebox.showerror("Ошибка ввода", f"{e}")
            return

        # Измеряем время подготовки данных
        prep_start = time.time()
        max_buffs = [b for b, v in self.selected_buffs if v.lower() == 'max']
        required_buffs = {b: v for b, v in self.selected_buffs if v.lower() != 'max'}

        combined_artifacts = self.artifacts + self.user_artifacts
        prep_time = time.time() - prep_start
        print(f"[DEBUG] Подготовка данных: {prep_time:.3f} сек")
        print(f"[DEBUG] Всего артефактов: {len(combined_artifacts)}")
        print(f"[DEBUG] Требуемые баффы: {required_buffs}")
        print(f"[DEBUG] Max баффы: {max_buffs}")

        # Очистка вкладок
        ui_start = time.time()
        for tab in self.tab_control.tabs():
            self.tab_control.forget(tab)
        ui_time = time.time() - ui_start
        print(f"[DEBUG] Очистка UI: {ui_time:.3f} сек")

        # Предварительное кэширование контрартефактов (если кэш пуст)
        if not counterartifact_cache:
            print("[DEBUG] Кэш контрартефактов пуст, начинаем предварительное кэширование...")
            cache_start = time.time()
            cached_count = prepare_counterartifact_cache(combined_artifacts, max_allowed_debuffs)
            cache_time = time.time() - cache_start
            print(f"[DEBUG] Предварительное кэширование завершено: {cache_time:.3f} сек")
        else:
            print(f"[DEBUG] Кэш контрартефактов уже содержит {len(counterartifact_cache)} записей")

        # Стандартный алгоритм
        print("Используется стандартный алгоритм...")
        algorithm_start = time.time()
        containers = find_optimal_combination_with_counterartifact(
            combined_artifacts,
            required_buffs,
            max_allowed_debuffs,
            max_slots,
            min_quality,
            max_quality,
            max_buffs
        )
        algorithm_time = time.time() - algorithm_start
        print(f"[DEBUG] Время основного алгоритма: {algorithm_time:.3f} сек")
        
        if not containers:
            print("[DEBUG] Основной алгоритм не нашел результатов, запускается дополнительный поиск")
            messagebox.showinfo("Результат", "Нет оптимальных комбинаций. Запускается дополнительный перебор.")
            additional_start = time.time()
            additional_containers = self.additional_search(
                combined_artifacts, required_buffs, max_allowed_debuffs,
                max_slots, min_quality, max_quality, max_buffs
            )
            additional_time = time.time() - additional_start
            print(f"[DEBUG] Время дополнительного поиска: {additional_time:.3f} сек")
            
            if additional_containers:
                display_start = time.time()
                self.display_result(additional_containers)
                display_time = time.time() - display_start
                print(f"[DEBUG] Время отображения результатов: {display_time:.3f} сек")
            else:
                print("[DEBUG] Дополнительный поиск не нашел результатов")
                messagebox.showinfo("Результат", "Нет подходящих комбинаций даже после дополнительного перебора.")
            return
        
        # Отображение результатов
        display_start = time.time()
        self.display_result(containers, user_limits=user_limits)
        display_time = time.time() - display_start
        print(f"[DEBUG] Время отображения результатов: {display_time:.3f} сек")
        
        total_time = time.time() - start_time
        print(f"[DEBUG] Общее время start_optimization: {total_time:.3f} сек")
        
        # Сохраняем кэш контрартефактов после завершения поиска
        save_counterartifact_cache()
        self.update_cache_info()

    def additional_search(self, combined_artifacts, required_buffs, max_allowed_debuffs, max_slots, min_quality, max_quality, max_buffs):
        start_time = time.time()
        print(f"[DEBUG] Начало additional_search: {time.strftime('%H:%M:%S')}")
        
        st_slots = max_slots if protection >= 10 else max_slots - 1
        print(f"[DEBUG] Используется {st_slots} слотов для дополнительного поиска")
        
        find_start = time.time()
        matching_artifacts = find_artifacts_by_buffs(combined_artifacts, required_buffs, max_buffs)
        find_time = time.time() - find_start
        print(f"[DEBUG] Поиск подходящих артефактов для дополнительного поиска: {find_time:.3f} сек, найдено: {len(matching_artifacts)}")

        def closeness_score(total_buffs, required_buffs):
            score = 0
            for buff, req in required_buffs.items():
                if req == '*':
                    if buff in total_buffs:
                        score -= total_buffs[buff]
                    else:
                        score += 100
                elif isinstance(req, str) and req.startswith('>'):
                    try:
                        need = float(req[1:])
                        actual = total_buffs.get(buff, 0)
                        if actual >= need:
                            score -= actual
                        else:
                            score += (need - actual) * 10
                    except:
                        score += 100
                else:
                    try:
                        val = float(req)
                        actual = total_buffs.get(buff, 0)
                        deviation = abs(val - actual)
                        score += deviation * 10
                    except:
                        score += 100
            return score

        combo_start = time.time()
        combos = combinations_with_replacement(matching_artifacts, st_slots)
        combo_time = time.time() - combo_start
        print(f"[DEBUG] Создание комбинаций для дополнительного поиска: {combo_time:.3f} сек")
        
        scored_combos = []
        main_loop_time = 0
        scoring_time = 0

        with tqdm(total=len(list(combinations_with_replacement(matching_artifacts, st_slots))), desc="Дополнительный перебор") as bar:
            for combo in combinations_with_replacement(matching_artifacts, st_slots):
                loop_start = time.time()
                params_list = []
                for art in combo:
                    if art.is_user_artifact:
                        params_list.append((int(art.quality), int(art.potential)))
                    else:
                        # Начальный потенциал 5 вместо 0
                        params_list.append((min_quality, 5))

                while True:
                    done = True
                    for i in range(len(combo)):
                        a = combo[i]
                        if a.is_user_artifact:
                            continue
                        q, p = params_list[i]
                        if q != max_quality or p != 15:
                            done = False
                            break
                    if done:
                        break

                    for i in range(len(combo)):
                        a = combo[i]
                        q, p = params_list[i]
                        if a.is_user_artifact:
                            continue
                        if q < 106:
                            params_list[i] = (q + 1, p)
                        elif q >= 106 and q < max_quality and p < 15:
                            # Увеличиваем потенциал на 5 с ограничением до 15
                            new_p = min(p + 5, 15)
                            params_list[i] = (q, new_p)
                        elif q < max_quality and p == 15:
                            params_list[i] = (q + 1, p)
                    
                    # Проверяем комбинацию
                    adjusted = []
                    user_artifacts_in_combination = set()
                    valid = True
                    for art, (q, p) in zip(combo, params_list):
                        if art.is_user_artifact:
                            if art.name in user_artifacts_in_combination:
                                valid = False
                                break
                            user_artifacts_in_combination.add(art.name)
                            new_art = Artifact(
                                art.name,
                                art.base_buffs,
                                art.debuffs,
                                art.quality,
                                art.potential,
                                art.additional_features,
                                is_user_artifact=True
                            )
                        else:
                            new_art = Artifact(
                                art.name,
                                art.base_buffs,
                                art.debuffs,
                                q,
                                p,
                                art.additional_features,
                                is_user_artifact=False
                            )
                        adjusted.append(new_art)
                    if not valid:
                        bar.update(1)
                        continue

                    tb = calculate_total_buffs(adjusted)
                    score_start = time.time()
                    score = closeness_score(tb, required_buffs)
                    scoring_time += time.time() - score_start
                    scored_combos.append((score, adjusted))
                    bar.update(1)
                
                main_loop_time += time.time() - loop_start

        print(f"[DEBUG] Основной цикл дополнительного поиска: {main_loop_time:.3f} сек")
        print(f"[DEBUG] Время подсчета очков: {scoring_time:.3f} сек")
        
        # Сортировка и фильтрация результатов
        sort_start = time.time()
        scored_combos.sort(key=lambda x: x[0])
        top_100 = scored_combos[:5000]
        sort_time = time.time() - sort_start
        print(f"[DEBUG] Сортировка результатов дополнительного поиска: {sort_time:.3f} сек")
        
        valid_containers = []
        container_check_time = 0
        counterartifact_search_time = 0

        for score, combo in tqdm(top_100, desc="Подбор контрартефактов"):
            check_start = time.time()
            c = Container(name=name, capacity=max_slots, protection=protection)
            for art in combo:
                c.add_artifact(art)
            tdb = c.calculate_total_debuffs()
            tdb["Холод"] = sum(a.calculate_debuffs().get("Холод", 0) for a in c.artifacts)

            if check_debuff_limits(c, max_allowed_debuffs):
                valid_containers.append((score, c))
                container_check_time += time.time() - check_start
                continue

            exceed = False
            to_mitigate = {}
            for db, lim in max_allowed_debuffs.items():
                eff = tdb.get(db, 0)
                if eff > lim:
                    exceed = True
                    if db == "Холод":
                        needed = eff - lim
                    else:
                        needed = (eff - lim) / (1 - protection / 100)
                    to_mitigate[db] = needed
            if exceed:
                counter_start = time.time()
                cnt = find_counterartifact_for_debuff(c, combined_artifacts, to_mitigate)
                if cnt and len(c.artifacts) < max_slots:
                    c.add_artifact(cnt)
                    tdb2 = c.calculate_total_debuffs()
                    tdb2["Холод"] = sum(a.calculate_debuffs().get("Холод", 0) for a in c.artifacts)
                    if check_debuff_limits(c, max_allowed_debuffs):
                        valid_containers.append((score, c))
                counterartifact_search_time += time.time() - counter_start
            
            container_check_time += time.time() - check_start

        print(f"[DEBUG] Время проверки контейнеров в дополнительном поиске: {container_check_time:.3f} сек")
        print(f"[DEBUG] Время поиска контрартефактов в дополнительном поиске: {counterartifact_search_time:.3f} сек")

        if valid_containers:
            filter_start = time.time()
            if max_buffs:
                max_buffs_values = {}
                for b in max_buffs:
                    mv = max(c.calculate_total_buffs().get(b, 0) for s, c in valid_containers)
                    max_buffs_values[b] = mv
                filtered = []
                for s, c in valid_containers:
                    meets = all(
                        c.calculate_total_buffs().get(b, 0) >= max_buffs_values[b] * 0.9
                        for b in max_buffs
                    )
                    if meets:
                        filtered.append(c)
            else:
                filtered = [c for s, c in valid_containers]

            def user_artifact_count(container):
                return sum(1 for art in container.artifacts if art.is_user_artifact)

            filtered.sort(key=user_artifact_count, reverse=True)
            unique_containers = []
            comboset = set()
            for cc in filtered:
                comb_names = tuple(sorted(a.name for a in cc.artifacts))
                if comb_names not in comboset:
                    comboset.add(comb_names)
                    unique_containers.append(cc)
                if len(unique_containers) == 5:
                    break
            
            filter_time = time.time() - filter_start
            print(f"[DEBUG] Фильтрация результатов дополнительного поиска: {filter_time:.3f} сек")
            
            total_time = time.time() - start_time
            print(f"[DEBUG] Общее время additional_search: {total_time:.3f} сек")
            return unique_containers
        else:
            print("Нет подходящих комбинаций даже после дополнительного перебора.\n")
            total_time = time.time() - start_time
            print(f"[DEBUG] Общее время additional_search: {total_time:.3f} сек")
            return None

    def display_result(self, containers, user_limits):
        # Определение допустимых дебаффов и специальных баффов
        ALLOWED_DEBUFFS = {"Биологическое заражение", "Радиация", "Пси-излучение", "Температура", "Холод"}
        SPECIAL_BUFFS = {"Горение", "Кровотечение"}
        # Параметры, которые могут быть как баффами, так и дебаффами в зависимости от знака
        DUAL_PARAMS = {
            "Пулестойкость", "Точность", "Скорость перезарядки", "Скорость передвижения",
            "Живучесть", "Эффективность лечения",
            "Реакция на электричество", "Реакция на ожог", "Реакция на разрыв", "Реакция на хим. ожог"
        }
        # Параметры, которые являются баффами при отрицательных значениях
        INVERSE_DUAL_PARAMS = {"Отдача", "Покачивание"}

        user_limits = user_limits or {}

        for idx, container in enumerate(containers):
            tab = ttk.Frame(self.tab_control)
            self.tab_control.add(tab, text=f"Сборка {idx + 1}")
            result_text = tk.Text(tab, height=15, wrap=tk.WORD, state='normal')
            result_text.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
            
            # Настройка цветов для тегов
            result_text.tag_configure("user_artifact", foreground="green")
            result_text.tag_configure("buff", foreground="#136e2f")  # Зеленый цвет для баффов
            result_text.tag_configure("debuff", foreground="#C15252")  # Красный цвет для дебаффов
            result_text.tag_configure("header", font=("Arial", 10, "bold"))

            # Вывод основной информации о сборке
            result_text.insert(tk.END, f"Сборка {idx + 1}:\n\n", "header")
            result_text.insert(tk.END, f"Кол-во слотов: {container.capacity}\n")
            result_text.insert(tk.END, f"Внутренняя защита: {container.protection}%\n")
            result_text.insert(tk.END, "\nАртефакты:\n", "header")
            for art in container.artifacts:
                base_txt = (
                    f"  {art.name} (Качество: {art.quality}%, "
                    f"Потенциал: {art.potential}, "
                    f"user={art.is_user_artifact})\n"
                )
                if art.is_user_artifact:
                    result_text.insert(tk.END, base_txt, "user_artifact")
                else:
                    result_text.insert(tk.END, base_txt)

            # Получаем все эффекты единым методом
            all_effects = container.calculate_all_effects()

            # Учитываем пользовательские лимиты
            for effect_name, limit_value in user_limits.items():
                if limit_value < 0:  # Проверяем, что значение отрицательное
                    if effect_name in all_effects:
                        all_effects[effect_name] -= limit_value  # Прибавляем отрицательное значение
                    else:
                        all_effects[effect_name] = limit_value  # Добавляем новый параметр с отрицательным значением
                else:
                    if effect_name in all_effects:
                        all_effects[effect_name] -= limit_value

            # Разделяем на баффы и дебаффы для отображения
            filtered_buffs = {}
            filtered_debuffs = {}

            for effect_name, effect_value in all_effects.items():
                if effect_name in ALLOWED_DEBUFFS:
                    # Для параметров из ALLOWED_DEBUFFS
                    if effect_value > 0:
                        # Положительные значения — дебаффы
                        filtered_debuffs[effect_name] = effect_value
                    elif effect_value < 0:
                        # Отрицательные значения — баффы (со знаком минус)
                        filtered_buffs[effect_name] = effect_value  # Сохраняем значение как есть (с минусом)
                elif effect_name in SPECIAL_BUFFS:
                    # Для параметров из SPECIAL_BUFFS (всегда баффы, независимо от знака)
                    filtered_buffs[effect_name] = effect_value
                elif effect_name in INVERSE_DUAL_PARAMS:
                    # Для параметров из INVERSE_DUAL_PARAMS (баффы при отрицательных значениях)
                    if effect_value < 0:
                        # Отрицательные значения — баффы
                        filtered_buffs[effect_name] = effect_value
                    elif effect_value > 0:
                        # Положительные значения — дебаффы
                        filtered_debuffs[effect_name] = effect_value
                elif effect_name in DUAL_PARAMS:
                    # Для параметров из DUAL_PARAMS (обычная логика)
                    if effect_value > 0:
                        # Положительные значения — баффы
                        filtered_buffs[effect_name] = effect_value
                    elif effect_value < 0:
                        # Отрицательные значения — дебаффы
                        filtered_debuffs[effect_name] = effect_value
                elif effect_value > 0:
                    # Все остальные положительные значения — баффы
                    filtered_buffs[effect_name] = effect_value
                elif effect_value < 0:
                    # Все остальные отрицательные значения — дебаффы
                    filtered_debuffs[effect_name] = effect_value

            # Вывод общих баффов (сортировка по алфавиту)
            result_text.insert(tk.END, "\nОбщие баффы:\n", "header")
            if filtered_buffs:
                rounded_buffs = {k: round(v, 2) for k, v in filtered_buffs.items()}
                # Сортируем по алфавиту
                sorted_buffs = sorted(rounded_buffs.items(), key=lambda x: x[0])
                for bf, val in sorted_buffs:
                    result_text.insert(tk.END, f"  {bf}: {val}\n", "buff")
            else:
                result_text.insert(tk.END, "  Нет баффов.\n")

            # Вывод общих дебаффов (сортировка по алфавиту)
            result_text.insert(tk.END, "\nОбщие дебаффы:\n", "header")
            if filtered_debuffs:
                rounded_debuffs = {k: round(v, 2) for k, v in filtered_debuffs.items()}
                # Сортируем по алфавиту
                sorted_debuffs = sorted(rounded_debuffs.items(), key=lambda x: x[0])
                for db, dv in sorted_debuffs:
                    result_text.insert(tk.END, f"  {db}: {dv}\n", "debuff")
            else:
                result_text.insert(tk.END, "  Нет дебаффов.\n")

            # Настройка разметки
            tab.grid_rowconfigure(0, weight=1)
            tab.grid_columnconfigure(0, weight=1)
            result_text.config(state='disabled')

    def calculate_all_effects(self):
        """
        Единый метод для расчета всех эффектов (баффов и дебаффов).
        Правильно обрабатывает параметры, которые могут быть как баффами, так и дебаффами.
        """
        # Определение категорий параметров
        ALLOWED_DEBUFFS = {"Биологическое заражение", "Радиация", "Пси-излучение", "Температура", "Холод"}
        SPECIAL_BUFFS = {"Горение", "Кровотечение"}
        DUAL_PARAMS = {
            "Пулестойкость", "Точность", "Скорость перезарядки", "Скорость передвижения",
            "Живучесть", "Эффективность лечения",
            "Реакция на электричество", "Реакция на ожог", "Реакция на разрыв", "Реакция на хим. ожог"
        }
        INVERSE_DUAL_PARAMS = {"Отдача", "Покачивание"}
        
        # Словарь для накопления всех эффектов
        all_effects = defaultdict(float)
        
        # Собираем все эффекты от всех артефактов
        for art in self.artifacts:
            # Получаем баффы и дебаффы артефакта
            buffs = art.calculate_buffs()
            debuffs = art.calculate_debuffs()
            
            # Добавляем все эффекты в общий словарь
            for param, value in buffs.items():
                all_effects[param] += value
            for param, value in debuffs.items():
                all_effects[param] += value
        
        # Применяем защиту контейнера к дебаффам (кроме "Холод")
        for param in list(all_effects.keys()):
            if param in ALLOWED_DEBUFFS and param != "Холод" and all_effects[param] > 0:
                all_effects[param] *= (1 - self.protection / 100)
        
        return dict(all_effects)

    def calculate_total_debuffs(self):
        """
        Метод для обратной совместимости. Использует новый подход к расчету эффектов.
        """
        all_effects = self.calculate_all_effects()
        
        # Определение категорий параметров
        ALLOWED_DEBUFFS = {"Биологическое заражение", "Радиация", "Пси-излучение", "Температура", "Холод"}
        DUAL_PARAMS = {
            "Пулестойкость", "Точность", "Скорость перезарядки", "Скорость передвижения",
            "Живучесть", "Эффективность лечения",
            "Реакция на электричество", "Реакция на ожог", "Реакция на разрыв", "Реакция на хим. ожог"
        }
        INVERSE_DUAL_PARAMS = {"Отдача", "Покачивание"}
        
        # Фильтруем только дебаффы
        debuffs = {}
        for param, value in all_effects.items():
            if param in ALLOWED_DEBUFFS:
                if value > 0:  # Положительные значения — дебаффы
                    debuffs[param] = value
            elif param in DUAL_PARAMS:
                if value < 0:  # Отрицательные значения — дебаффы
                    debuffs[param] = value
            elif param in INVERSE_DUAL_PARAMS:
                if value > 0:  # Положительные значения — дебаффы
                    debuffs[param] = value
        
        return debuffs

    def calculate_total_buffs(self):
        """
        Метод для обратной совместимости. Использует новый подход к расчету эффектов.
        """
        all_effects = self.calculate_all_effects()
        
        # Определение категорий параметров
        ALLOWED_DEBUFFS = {"Биологическое заражение", "Радиация", "Пси-излучение", "Температура", "Холод"}
        SPECIAL_BUFFS = {"Горение", "Кровотечение"}
        DUAL_PARAMS = {
            "Пулестойкость", "Точность", "Скорость перезарядки", "Скорость передвижения",
            "Живучесть", "Эффективность лечения",
            "Реакция на электричество", "Реакция на ожог", "Реакция на разрыв", "Реакция на хим. ожог"
        }
        INVERSE_DUAL_PARAMS = {"Отдача", "Покачивание"}
        
        # Фильтруем только баффы
        buffs = {}
        for param, value in all_effects.items():
            if param in ALLOWED_DEBUFFS:
                if value < 0:  # Отрицательные значения — баффы (компенсации)
                    buffs[param] = value
            elif param in SPECIAL_BUFFS:
                # Всегда баффы
                buffs[param] = value
            elif param in DUAL_PARAMS:
                if value > 0:  # Положительные значения — баффы
                    buffs[param] = value
            elif param in INVERSE_DUAL_PARAMS:
                if value < 0:  # Отрицательные значения — баффы
                    buffs[param] = value
            else:
                # Все остальные параметры
                if value > 0:  # Положительные значения — баффы
                    buffs[param] = value
        
        return buffs

def prepare_counterartifact_cache(all_artifacts, max_allowed_debuffs):
    """
    Предварительно подготавливает кэш контрартефактов для всех возможных комбинаций дебаффов.
    Это значительно ускорит поиск контрартефактов во время основного алгоритма.
    """
    start_time = time.time()
    print(f"[DEBUG] Начало подготовки кэша контрартефактов: {time.strftime('%H:%M:%S')}")
    
    # Получаем все возможные дебаффы
    all_debuffs = set()
    for art in all_artifacts:
        all_debuffs.update(art.base_buffs.keys())
    
    # Фильтруем только те дебаффы, которые есть в max_allowed_debuffs
    relevant_debuffs = [db for db in all_debuffs if db in max_allowed_debuffs]
    print(f"[DEBUG] Релевантные дебаффы для кэширования: {relevant_debuffs}")
    
    # Генерируем все возможные комбинации дебаффов (до 3 дебаффов одновременно)
    cache_combinations = []
    for i in range(1, min(4, len(relevant_debuffs) + 1)):
        for combo in combinations(relevant_debuffs, i):
            # Генерируем несколько вариантов значений для каждого дебаффа
            debuff_values = {}
            for db in combo:
                limit = max_allowed_debuffs[db]
                # Генерируем значения от 50% до 200% от лимита
                for multiplier in [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]:
                    value = limit * multiplier
                    debuff_values[db] = value
                    cache_combinations.append(debuff_values.copy())
                    debuff_values.clear()
    
    print(f"[DEBUG] Создано {len(cache_combinations)} комбинаций для кэширования")
    
    # Предварительно находим контрартефакты для каждой комбинации
    cached_count = 0
    for i, debuff_combo in enumerate(cache_combinations):
        if i % 100 == 0:  # Показываем прогресс каждые 100 комбинаций
            print(f"[DEBUG] Кэширование: {i}/{len(cache_combinations)} ({i/len(cache_combinations)*100:.1f}%)")
        
        # Создаем фиктивный контейнер для вызова функции
        dummy_container = Container("dummy", 1, 0)
        
        # Ищем контрартефакт для этой комбинации
        counterartifact = find_counterartifact_for_debuff(dummy_container, all_artifacts, debuff_combo)
        if counterartifact:
            cached_count += 1
    
    total_time = time.time() - start_time
    print(f"[DEBUG] Кэширование завершено: {cached_count} контрартефактов найдено за {total_time:.3f} сек")
    print(f"[DEBUG] Размер кэша: {len(counterartifact_cache)} записей")
    
    return cached_count

def can_mitigate_debuffs_fast(artifacts, debuffs_to_mitigate):
    """
    Быстрая проверка возможности компенсации дебаффов без создания объектов Artifact.
    Возвращает True, если есть хотя бы один артефакт, который может компенсировать дебаффы.
    """
    for art in artifacts:
        # Проверяем базовые баффы артефакта
        for debuff, needed_value in debuffs_to_mitigate.items():
            if debuff in art.base_buffs and art.base_buffs[debuff] < 0:
                # Быстрая оценка компенсации (без учета качества и потенциала)
                base_compensation = abs(art.base_buffs[debuff])
                if base_compensation >= needed_value * 0.5:  # Консервативная оценка
                    return True
    return False

# Точка входа
if __name__ == "__main__":
    root = tk.Tk()
    app = ArtifactOptimizerApp(root)
    root.mainloop()