# Проверяем доступность numpy
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    print("NumPy недоступен, будет использована заглушка")
    class np:
        @staticmethod
        def exp(x):
            import math
            return math.exp(x)

# Проверяем доступность sklearn
try:
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics.pairwise import cosine_similarity
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    print("Scikit-learn недоступен, будет использована заглушка")
    # Создаем заглушки для sklearn
    class StandardScaler:
        def __init__(self):
            pass
        def fit_transform(self, X):
            return X
        def transform(self, X):
            return X
    
    def cosine_similarity(X, Y=None):
        # Простая заглушка для косинусного сходства
        return [[1.0]]

import json
from itertools import combinations_with_replacement
from collections import defaultdict

class AdvancedScoringSystem:
    def __init__(self):
        self.scaler = StandardScaler()
        self.buff_weights = self.load_buff_weights()
        
    def load_buff_weights(self):
        """Загружает веса для различных типов баффов"""
        # Веса основаны на важности баффов в игре
        return {
            "Живучесть": 1.5,
            "Пулестойкость": 1.3,
            "Точность": 1.2,
            "Скорость передвижения": 1.1,
            "Скорость перезарядки": 1.0,
            "Эффективность лечения": 1.4,
            "Горение": 1.6,
            "Кровотечение": 1.6,
            # Дебаффы имеют отрицательные веса
            "Биологическое заражение": -2.0,
            "Радиация": -2.0,
            "Пси-излучение": -1.5,
            "Температура": -1.8,
            "Холод": -1.2
        }
    
    def calculate_comprehensive_score(self, container, required_buffs, max_buffs, user_preferences=None):
        """Комплексная оценка комбинации артефактов"""
        
        # Получаем все эффекты
        all_effects = container.calculate_all_effects()
        
        # 1. Оценка соответствия требованиям (40% веса)
        requirement_score = self.calculate_requirement_score(all_effects, required_buffs, max_buffs)
        
        # 2. Оценка дебаффов (25% веса)
        debuff_score = self.calculate_debuff_score(all_effects)
        
        # 3. Оценка синергии (20% веса)
        synergy_score = self.calculate_synergy_score(container.artifacts)
        
        # 4. Оценка эффективности использования слотов (15% веса)
        efficiency_score = self.calculate_efficiency_score(container)
        
        # Взвешенная сумма
        total_score = (
            requirement_score * 0.4 +
            debuff_score * 0.25 +
            synergy_score * 0.2 +
            efficiency_score * 0.15
        )
        
        return total_score
    
    def calculate_requirement_score(self, all_effects, required_buffs, max_buffs):
        """Оценивает соответствие требуемым баффам"""
        score = 0
        
        # Проверяем обычные требования
        for buff, required in required_buffs.items():
            if buff in all_effects:
                if required == '*':
                    score += all_effects[buff] * self.buff_weights.get(buff, 1.0)
                elif isinstance(required, str) and required.startswith('>'):
                    need = float(required[1:])
                    if all_effects[buff] >= need:
                        score += all_effects[buff] * self.buff_weights.get(buff, 1.0)
                    else:
                        score -= (need - all_effects[buff]) * 10
                else:
                    try:
                        target = float(required)
                        deviation = abs(all_effects[buff] - target)
                        # Используем гауссову функцию для плавного штрафа
                        penalty = np.exp(-deviation / 10)
                        score += all_effects[buff] * penalty * self.buff_weights.get(buff, 1.0)
                    except:
                        score -= 100
            else:
                score -= 50
        
        # Проверяем max_buffs
        if max_buffs:
            max_values = {}
            for buff in max_buffs:
                if buff in all_effects:
                    max_values[buff] = all_effects[buff]
            
            if max_values:
                # Нормализуем значения max_buffs
                max_score = sum(max_values.values())
                score += max_score * 0.5
        
        return score
    
    def calculate_debuff_score(self, all_effects):
        """Оценивает дебаффы с учетом их важности"""
        score = 0
        debuff_types = ["Биологическое заражение", "Радиация", "Пси-излучение", "Температура", "Холод"]
        
        for debuff in debuff_types:
            if debuff in all_effects and all_effects[debuff] > 0:
                # Экспоненциальный штраф за высокие дебаффы
                penalty = np.exp(all_effects[debuff] / 2) - 1
                score -= penalty * abs(self.buff_weights.get(debuff, -1.0))
        
        return score
    
    def calculate_synergy_score(self, artifacts):
        """Оценивает синергию между артефактами"""
        if len(artifacts) < 2:
            return 0
        
        # Анализируем комплементарность баффов
        all_buffs = defaultdict(list)
        for art in artifacts:
            for buff, value in art.base_buffs.items():
                all_buffs[buff].append(value)
        
        synergy_score = 0
        
        # Бонус за разнообразие баффов
        unique_buffs = len(all_buffs)
        synergy_score += unique_buffs * 2
        
        # Штраф за избыточность
        for buff, values in all_buffs.items():
            if len(values) > 1:
                # Если много артефактов дают один бафф
                total_value = sum(values)
                if total_value > 30:  # Избыточность
                    synergy_score -= (total_value - 30) * 0.1
        
        # Бонус за комплементарные пары
        buff_pairs = [
            ("Живучесть", "Пулестойкость"),
            ("Точность", "Скорость перезарядки"),
            ("Скорость передвижения", "Живучесть")
        ]
        
        for buff1, buff2 in buff_pairs:
            if buff1 in all_buffs and buff2 in all_buffs:
                synergy_score += 5  # Бонус за комплементарность
        
        return synergy_score
    
    def calculate_efficiency_score(self, container):
        """Оценивает эффективность использования слотов"""
        if container.capacity == 0:
            return 0
        
        # Процент заполнения
        fill_ratio = len(container.artifacts) / container.capacity
        
        # Бонус за полное использование слотов
        efficiency_bonus = fill_ratio * 10
        
        # Штраф за неэффективное использование
        if fill_ratio < 0.5:
            efficiency_bonus -= 5
        
        return efficiency_bonus
    
    def rank_combinations(self, combinations, required_buffs, max_buffs, user_preferences=None):
        """Ранжирует комбинации по комплексной оценке"""
        scored_combinations = []
        
        for combo in combinations:
            # Создаем временный контейнер для оценки
            temp_container = type('TempContainer', (), {
                'artifacts': combo,
                'capacity': len(combo),
                'protection': 0,  # Будет установлено позже
                'calculate_all_effects': lambda: self.calculate_effects_for_combo(combo)
            })()
            
            score = self.calculate_comprehensive_score(
                temp_container, required_buffs, max_buffs, user_preferences
            )
            
            scored_combinations.append((combo, score))
        
        # Сортируем по убыванию score
        scored_combinations.sort(key=lambda x: x[1], reverse=True)
        
        return scored_combinations
    
    def calculate_effects_for_combo(self, combo):
        """Вычисляет эффекты для комбинации артефактов"""
        all_effects = defaultdict(float)
        
        for art in combo:
            buffs = art.calculate_buffs()
            debuffs = art.calculate_debuffs()
            
            for buff, value in buffs.items():
                all_effects[buff] += value
            
            for debuff, value in debuffs.items():
                all_effects[debuff] += value
        
        return dict(all_effects)

class MultiObjectiveOptimizer:
    """Многокритериальный оптимизатор"""
    
    def __init__(self):
        self.scoring_system = AdvancedScoringSystem()
    
    def optimize_multi_objective(self, artifacts, required_buffs, max_buffs, max_slots, 
                               min_quality, max_quality, weights=None):
        """Многокритериальная оптимизация"""
        
        if weights is None:
            weights = {
                'requirement_match': 0.4,
                'debuff_minimization': 0.25,
                'synergy': 0.2,
                'efficiency': 0.15
            }
        
        # Генерируем комбинации
        combinations = list(combinations_with_replacement(artifacts, max_slots))
        
        # Оцениваем каждую комбинацию по всем критериям
        multi_objective_scores = []
        
        for combo in combinations:
            scores = self.evaluate_multi_objective(combo, required_buffs, max_buffs)
            multi_objective_scores.append((combo, scores))
        
        # Находим парето-оптимальные решения
        pareto_front = self.find_pareto_front(multi_objective_scores)
        
        # Ранжируем по взвешенной сумме
        weighted_scores = []
        for combo, scores in pareto_front:
            weighted_score = sum(scores[key] * weights[key] for key in weights)
            weighted_scores.append((combo, weighted_score))
        
        weighted_scores.sort(key=lambda x: x[1], reverse=True)
        
        return weighted_scores[:10]  # Возвращаем топ-10
    
    def evaluate_multi_objective(self, combo, required_buffs, max_buffs):
        """Оценивает комбинацию по нескольким критериям"""
        # Создаем временный контейнер
        temp_container = type('TempContainer', (), {
            'artifacts': combo,
            'calculate_all_effects': lambda: self.calculate_effects_for_combo(combo)
        })()
        
        all_effects = temp_container.calculate_all_effects()
        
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

# Пример использования
if __name__ == "__main__":
    scoring_system = AdvancedScoringSystem()
    multi_optimizer = MultiObjectiveOptimizer()
    # Здесь будет загрузка артефактов и запуск многокритериальной оптимизации 