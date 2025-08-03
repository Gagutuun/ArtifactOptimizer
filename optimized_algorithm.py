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
import heapq
from typing import List, Dict, Set, Tuple, Optional

class OptimizedArtifactOptimizer:
    def __init__(self):
        self.artifacts = []
        self.user_artifacts = []
        self.buff_index = defaultdict(list)  # Индекс артефактов по баффам
        self.synergy_cache = {}  # Кэш синергий
        
    def build_buff_index(self):
        """Создает индекс артефактов по баффам для быстрого поиска"""
        self.buff_index.clear()
        all_artifacts = self.artifacts + self.user_artifacts
        
        for artifact in all_artifacts:
            for buff in artifact.base_buffs:
                self.buff_index[buff].append(artifact)
        
        # Сортируем артефакты по силе баффа
        for buff in self.buff_index:
            self.buff_index[buff].sort(
                key=lambda a: a.base_buffs.get(buff, 0),
                reverse=True
            )
    
    def find_optimal_artifacts_by_buffs(self, required_buffs: Dict, max_buffs: List[str]) -> List:
        """Улучшенная фильтрация артефактов с учетом синергии"""
        all_required = set(required_buffs.keys()) | set(max_buffs)
        
        # Находим артефакты для каждого требуемого баффа
        artifact_scores = defaultdict(float)
        artifact_coverage = defaultdict(set)
        
        for buff in all_required:
            if buff in self.buff_index:
                for artifact in self.buff_index[buff][:20]:  # Топ-20 артефактов для каждого баффа
                    artifact_scores[artifact] += artifact.base_buffs.get(buff, 0)
                    artifact_coverage[artifact].add(buff)
        
        # Сортируем по покрытию и силе баффов
        def score_artifact(artifact):
            coverage_score = len(artifact_coverage[artifact]) / len(all_required)
            buff_score = artifact_scores[artifact]
            return coverage_score * 0.7 + buff_score * 0.3
        
        candidates = list(artifact_scores.keys())
        candidates.sort(key=score_artifact, reverse=True)
        
        return candidates[:min(50, len(candidates))]  # Ограничиваем количество кандидатов
    
    def calculate_synergy_score(self, artifacts: List) -> float:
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
    
    def smart_combination_generator(self, artifacts: List, max_slots: int, required_buffs: Dict):
        """Умный генератор комбинаций с ранним отсечением"""
        if max_slots == 1:
            for art in artifacts:
                yield [art]
            return
        
        # Начинаем с лучших артефактов
        sorted_artifacts = sorted(artifacts, key=lambda a: sum(a.base_buffs.values()), reverse=True)
        
        def generate_combinations(current_combo, remaining_slots, min_required_buffs):
            if remaining_slots == 0:
                yield current_combo
                return
            
            # Проверяем, можем ли мы достичь требуемых баффов
            current_buffs = defaultdict(float)
            for art in current_combo:
                for buff, value in art.base_buffs.items():
                    current_buffs[buff] += value
            
            # Раннее отсечение: если не можем достичь требуемых баффов
            for buff, required_value in min_required_buffs.items():
                if current_buffs[buff] < required_value * 0.5:  # Если не достигли даже половины
                    return
            
            # Выбираем следующие артефакты
            for i, art in enumerate(sorted_artifacts):
                if art not in current_combo:
                    new_combo = current_combo + [art]
                    yield from generate_combinations(new_combo, remaining_slots - 1, min_required_buffs)
        
        yield from generate_combinations([], max_slots, required_buffs)
    
    def optimize_with_branch_and_bound(self, artifacts: List, required_buffs: Dict, max_slots: int, 
                                     min_quality: int, max_quality: int) -> List:
        """Оптимизированный поиск с методом ветвей и границ"""
        
        best_combinations = []
        best_score = float('-inf')
        
        def evaluate_combination(combo: List) -> float:
            """Оценивает комбинацию артефактов"""
            if not combo:
                return float('-inf')
            
            # Рассчитываем баффы с оптимальными параметрами
            total_buffs = defaultdict(float)
            for art in combo:
                if art.is_user_artifact:
                    # Используем оригинальные параметры пользовательского артефакта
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
        
        # Используем приоритетную очередь для лучших комбинаций
        pq = []
        
        def explore_combinations(current_combo, remaining_slots, start_idx):
            nonlocal best_score
            
            # Оцениваем текущую комбинацию
            current_score = evaluate_combination(current_combo)
            
            # Обновляем лучший результат
            if current_score > best_score:
                best_score = current_score
                best_combinations.append((current_combo.copy(), current_score))
                best_combinations.sort(key=lambda x: x[1], reverse=True)
                best_combinations = best_combinations[:10]  # Держим только топ-10
            
            if remaining_slots == 0:
                return
            
            # Верхняя граница для оставшихся слотов
            max_possible_bonus = remaining_slots * 50  # Примерная оценка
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

# Пример использования
if __name__ == "__main__":
    optimizer = OptimizedArtifactOptimizer()
    # Здесь будет загрузка артефактов и запуск оптимизации 