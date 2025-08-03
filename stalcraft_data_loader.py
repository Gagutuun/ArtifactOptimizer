import requests
import json
import os
import re
import logging
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin
from datetime import datetime

# Настройка логирования
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('stalcraft_loader.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class StalcraftDataLoader:
    """
    Класс для загрузки данных артефактов из API STALCRAFT Wiki
    """
    
    def __init__(self, api_url: str = "https://stalcraft.wiki/api/builds-calculator/items/?category=artefact"):
        self.api_url = api_url
        self.session = requests.Session()
        # Устанавливаем User-Agent для избежания блокировки
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self._artifacts_cache = None  # Кэш для хранения всех артефактов
        logger.info(f"Инициализирован StalcraftDataLoader с URL: {api_url}")
    
    def _fetch_all_artifacts(self) -> List[Dict[str, Any]]:
        """
        Делает один запрос к API и получает все артефакты
        """
        try:
            logger.info("Запрос к API STALCRAFT Wiki для получения всех артефактов")
            params = {'category': 'artefact'}
            response = self.session.get(self.api_url, params=params)
            response.raise_for_status()
            
            artifacts_data = response.json()
            logger.info(f"Получено {len(artifacts_data)} артефактов из API")
            return artifacts_data
            
        except requests.RequestException as e:
            logger.error(f"Ошибка при получении артефактов: {e}")
            return []
        except Exception as e:
            logger.error(f"Неожиданная ошибка при получении артефактов: {e}")
            return []
    
    def get_artifact_files(self) -> List[str]:
        """
        Получает список всех артефактов из API STALCRAFT Wiki
        Возвращает список exbo_id артефактов для совместимости
        """
        try:
            # Если кэш пустой, загружаем данные
            if self._artifacts_cache is None:
                self._artifacts_cache = self._fetch_all_artifacts()
            
            # Извлекаем exbo_id артефактов
            artifact_ids = []
            for artifact in self._artifacts_cache:
                if isinstance(artifact, dict) and 'exbo_id' in artifact:
                    artifact_ids.append(artifact['exbo_id'])
                    logger.debug(f"Найден артефакт: {artifact.get('name', {}).get('lines', {}).get('ru', 'Unknown')} (ID: {artifact['exbo_id']})")
            
            logger.info(f"Всего найдено {len(artifact_ids)} артефактов")
            return artifact_ids
            
        except Exception as e:
            logger.error(f"Ошибка при получении списка артефактов: {e}")
            return []
    
    def download_artifact_file(self, artifact_id: str) -> Optional[Dict[str, Any]]:
        """
        Получает данные артефакта по exbo_id из локального кэша
        """
        try:
            logger.debug(f"Получение данных артефакта: {artifact_id}")
            
            # Если кэш пустой, загружаем данные
            if self._artifacts_cache is None:
                self._artifacts_cache = self._fetch_all_artifacts()
            
            # Ищем артефакт по exbo_id в кэше
            for artifact in self._artifacts_cache:
                if isinstance(artifact, dict) and artifact.get('exbo_id') == artifact_id:
                    logger.debug(f"Найден артефакт {artifact_id}: {artifact.get('name', {}).get('lines', {}).get('ru', 'Unknown')}")
                    return artifact
            
            logger.warning(f"Артефакт с exbo_id {artifact_id} не найден")
            return None
            
        except Exception as e:
            logger.error(f"Ошибка при загрузке артефакта {artifact_id}: {e}")
            return None
    
    def extract_translation(self, translation_obj: Dict[str, Any], language: str = "ru") -> str:
        """
        Извлекает перевод из объекта перевода
        """
        logger.debug(f"Извлечение перевода из объекта: {translation_obj}")
        
        if isinstance(translation_obj, dict) and "lines" in translation_obj:
            result = translation_obj["lines"].get(language, "")
            logger.debug(f"Найден перевод в lines: {result}")
            return result
        elif isinstance(translation_obj, dict) and "text" in translation_obj:
            result = translation_obj["text"]
            logger.debug(f"Найден текст: {result}")
            return result
        elif isinstance(translation_obj, str):
            logger.debug(f"Объект уже является строкой: {translation_obj}")
            return translation_obj
        else:
            logger.warning(f"Неизвестный формат объекта перевода: {translation_obj}")
            return ""
    
    def parse_artifact_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Парсит данные артефакта из формата STALCRAFT Wiki API в формат для вашего приложения
        """
        logger.debug(f"Начало парсинга артефакта: {raw_data.get('exbo_id', 'unknown')}")
        
        artifact = {
            "name": "",
            "buffs": {},
            "debuffs": {},
            "quality": 100,
            "potential": 0,
            "additional_features": {}
        }
        
        # Список параметров с особой логикой для отрицательных значений
        special_params = [
            "Температура",
            "Биологическое заражение",
            "Холод",
            "Радиация",
            "Пси-излучение"
        ]
        
        # Извлекаем имя артефакта
        if "name" in raw_data:
            artifact["name"] = self.extract_translation(raw_data["name"])
            logger.debug(f"Извлечено имя артефакта: {artifact['name']}")
        
        # Если имя пустое, используем exbo_id
        if not artifact["name"] and "exbo_id" in raw_data:
            artifact["name"] = raw_data["exbo_id"]
            logger.debug(f"Использован exbo_id как имя: {artifact['name']}")
        
        # Парсим основные характеристики (stats) - попадают в buffs/debuffs
        if "stats" in raw_data:
            logger.debug(f"Найдено {len(raw_data['stats'])} основных характеристик")
            for stat in raw_data["stats"]:
                if isinstance(stat, dict) and stat.get("type") == "range":
                    name = stat.get('name', {})
                    prop_name = self.extract_translation(name)
                    
                    if prop_name and "value" in stat:
                        value_data = stat["value"]
                        min_val = value_data.get('min', 0)
                        max_val = value_data.get('max', 0)
                        is_positive = stat.get('is_positive', True)
                        
                        logger.debug(f"Найдена основная характеристика: {prop_name} [{min_val}, {max_val}], is_positive: {is_positive}")
                        
                        # Проверяем, является ли диапазон отрицательным
                        if min_val < 0 and max_val < 0:
                            # Отрицательный диапазон
                            if prop_name in special_params:
                                # Для особых параметров берем min_val (более отрицательное)
                                if is_positive:
                                    artifact["buffs"][prop_name] = min_val
                                    logger.debug(f"Добавлен основной бафф (особый параметр, отрицательный диапазон): {prop_name} = {min_val}")
                                else:
                                    artifact["debuffs"][prop_name] = min_val
                                    logger.debug(f"Добавлен основной дебафф (особый параметр, отрицательный диапазон): {prop_name} = {min_val}")
                            else:
                                # Для всех остальных параметров берем min_val (более отрицательное)
                                if is_positive:
                                    artifact["buffs"][prop_name] = min_val
                                    logger.debug(f"Добавлен основной бафф (отрицательный диапазон): {prop_name} = {min_val}")
                                else:
                                    artifact["debuffs"][prop_name] = min_val
                                    logger.debug(f"Добавлен основной дебафф (отрицательный диапазон): {prop_name} = {min_val}")
                        else:
                            # Положительный диапазон
                            if is_positive:
                                # Для положительных параметров берем максимальное значение
                                artifact["buffs"][prop_name] = max_val
                                logger.debug(f"Добавлен основной бафф: {prop_name} = {max_val}")
                            else:
                                # Для отрицательных параметров определяем логику
                                if prop_name in special_params:
                                    # Для специальных параметров с is_positive: false берем max_val
                                    artifact["debuffs"][prop_name] = max_val
                                    logger.debug(f"Добавлен основной дебафф (специальный): {prop_name} = {max_val}")
                                else:
                                    # Для остальных параметров берем min_val
                                    artifact["debuffs"][prop_name] = min_val
                                    logger.debug(f"Добавлен основной дебафф: {prop_name} = {min_val}")
        
        # Парсим дополнительные характеристики (additionalStats) - попадают в additional_features
        if "additionalStats" in raw_data:
            logger.debug(f"Найдено {len(raw_data['additionalStats'])} дополнительных характеристик")
            for stat in raw_data["additionalStats"]:
                if isinstance(stat, dict) and stat.get("type") == "artifactAdditionalPropertyRange":
                    name = stat.get('name', {})
                    prop_name = self.extract_translation(name)
                    
                    if prop_name and "value" in stat:
                        value_data = stat["value"]
                        min_val = value_data.get('min', 0)
                        max_val = value_data.get('max', 0)
                        is_positive = stat.get('is_positive', True)
                        
                        logger.debug(f"Найдена дополнительная характеристика: {prop_name} [{min_val}, {max_val}], is_positive: {is_positive}")
                        
                        # Проверяем, является ли диапазон отрицательным
                        if min_val < 0 and max_val < 0:
                            # Отрицательный диапазон
                            if prop_name in special_params:
                                # Для особых параметров берем min_val (более отрицательное)
                                artifact["additional_features"][prop_name] = min_val
                                logger.debug(f"Добавлена дополнительная характеристика (особый параметр, отрицательный диапазон): {prop_name} = {min_val}")
                            else:
                                # Для всех остальных параметров берем min_val (более отрицательное)
                                artifact["additional_features"][prop_name] = min_val
                                logger.debug(f"Добавлена дополнительная характеристика (отрицательный диапазон): {prop_name} = {min_val}")
                        else:
                            # Положительный диапазон
                            if is_positive:
                                # Для положительных параметров берем максимальное значение
                                artifact["additional_features"][prop_name] = max_val
                                logger.debug(f"Добавлена дополнительная характеристика: {prop_name} = {max_val}")
                            else:
                                # Для отрицательных параметров определяем логику
                                if prop_name in special_params:
                                    # Для специальных параметров с is_positive: false берем max_val
                                    artifact["additional_features"][prop_name] = max_val
                                    logger.debug(f"Добавлена дополнительная характеристика (специальная): {prop_name} = {max_val}")
                                else:
                                    # Для остальных параметров берем min_val
                                    artifact["additional_features"][prop_name] = min_val
                                    logger.debug(f"Добавлена дополнительная характеристика: {prop_name} = {min_val}")
        
        logger.info(f"Завершен парсинг артефакта '{artifact['name']}': {len(artifact['buffs'])} баффов, {len(artifact['debuffs'])} дебаффов, {len(artifact['additional_features'])} дополнительных")
        return artifact
    
    def load_all_artifacts(self) -> List[Dict[str, Any]]:
        """
        Загружает все артефакты из API STALCRAFT Wiki
        """
        logger.info("Начало загрузки всех артефактов")
        print("Загрузка артефактов из API...")
        
        # Делаем один запрос и получаем все артефакты
        if self._artifacts_cache is None:
            self._artifacts_cache = self._fetch_all_artifacts()
        
        if not self._artifacts_cache:
            logger.error("Не удалось получить артефакты из API")
            print("Не удалось получить артефакты из API")
            return []
        
        logger.info(f"Найдено {len(self._artifacts_cache)} артефактов")
        print(f"Найдено {len(self._artifacts_cache)} артефактов")
        
        all_artifacts = []
        successful_loads = 0
        failed_loads = 0
        
        # Обрабатываем все артефакты из кэша
        for raw_data in self._artifacts_cache:
            try:
                artifact = self.parse_artifact_data(raw_data)
                if artifact["name"]:  # Проверяем, что артефакт имеет имя
                    all_artifacts.append(artifact)
                    successful_loads += 1
                    logger.debug(f"Успешно обработан артефакт: {artifact['name']}")
                else:
                    logger.warning(f"Артефакт без имени пропущен: {raw_data.get('exbo_id', 'unknown')}")
            except Exception as e:
                failed_loads += 1
                logger.error(f"Ошибка при парсинге артефакта {raw_data.get('exbo_id', 'unknown')}: {e}")
                print(f"Ошибка при парсинге артефакта {raw_data.get('exbo_id', 'unknown')}: {e}")
        
        logger.info(f"Загрузка завершена: {successful_loads} успешно, {failed_loads} неудачно")
        print(f"Успешно загружено {len(all_artifacts)} артефактов")
        return all_artifacts
    
    def save_artifacts_to_file(self, artifacts: List[Dict[str, Any]], filename: str = "stalcraft_artifacts.json"):
        """
        Сохраняет загруженные артефакты в файл
        """
        try:
            logger.info(f"Сохранение {len(artifacts)} артефактов в файл: {filename}")
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(artifacts, f, ensure_ascii=False, indent=2)
            logger.info(f"Артефакты успешно сохранены в файл {filename}")
            print(f"Артефакты сохранены в файл {filename}")
        except Exception as e:
            logger.error(f"Ошибка при сохранении файла {filename}: {e}")
            print(f"Ошибка при сохранении файла: {e}")
    
    def update_artifacts_cache(self, cache_file: str = "artifacts_cache.json"):
        """
        Обновляет кэш артефактов
        """
        logger.info(f"Обновление кэша артефактов: {cache_file}")
        artifacts = self.load_all_artifacts()
        if artifacts:
            self.save_artifacts_to_file(artifacts, cache_file)
            logger.info("Кэш артефактов успешно обновлен")
            return True
        else:
            logger.error("Не удалось обновить кэш артефактов")
            return False

def check_internet_connection() -> bool:
    """Проверяет наличие интернет-соединения"""
    try:
        requests.get("https://www.google.com", timeout=5)
        return True
    except:
        return False

def load_cached_artifacts(cache_file: str = "artifacts_cache.json") -> Optional[List[Dict[str, Any]]]:
    """Загружает артефакты из кэша"""
    try:
        with open(cache_file, "r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        return None
    except Exception as e:
        logger.error(f"Ошибка при загрузке кэша: {e}")
        return None

def save_artifacts_to_cache(artifacts_data: List[Dict[str, Any]], cache_file: str = "artifacts_cache.json") -> bool:
    """Сохраняет артефакты в кэш"""
    try:
        with open(cache_file, "w", encoding="utf-8") as file:
            json.dump(artifacts_data, file, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f"Ошибка при сохранении кэша: {e}")
        return False

def archive_old_cache(cache_file: str = "artifacts_cache.json") -> Optional[str]:
    """Архивирует старый кэш"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        old_name = cache_file
        new_name = f"artifacts_cache_archive_{timestamp}.json"
        os.rename(old_name, new_name)
        logger.info(f"Старый кэш архивирован как: {new_name}")
        return new_name
    except Exception as e:
        logger.error(f"Ошибка при архивировании: {e}")
        return None

def compare_artifacts(old_data: List[Dict[str, Any]], new_data: List[Dict[str, Any]]) -> List[str]:
    """Сравнивает старые и новые данные артефактов"""
    changes = []
    
    # Создаем словари для быстрого поиска
    old_artifacts = {art["name"]: art for art in old_data}
    new_artifacts = {art["name"]: art for art in new_data}
    
    # Проверяем удаленные артефакты
    for name in old_artifacts:
        if name not in new_artifacts:
            changes.append(f"Удален артефакт: {name}")
    
    # Проверяем новые артефакты
    for name in new_artifacts:
        if name not in old_artifacts:
            changes.append(f"Добавлен новый артефакт: {name}")
    
    # Проверяем изменения в существующих артефактах
    for name in old_artifacts:
        if name in new_artifacts:
            old_art = old_artifacts[name]
            new_art = new_artifacts[name]
            
            # Сравниваем баффы
            for buff_name in set(old_art["buffs"].keys()) | set(new_art["buffs"].keys()):
                old_value = old_art["buffs"].get(buff_name, 0)
                new_value = new_art["buffs"].get(buff_name, 0)
                if old_value != new_value:
                    changes.append(f"Артефакт '{name}': бафф '{buff_name}' изменен с {old_value} на {new_value}")
            
            # Сравниваем дебаффы
            for debuff_name in set(old_art["debuffs"].keys()) | set(new_art["debuffs"].keys()):
                old_value = old_art["debuffs"].get(debuff_name, 0)
                new_value = new_art["debuffs"].get(debuff_name, 0)
                if old_value != new_value:
                    changes.append(f"Артефакт '{name}': дебафф '{debuff_name}' изменен с {old_value} на {new_value}")
            
            # Сравниваем дополнительные характеристики
            for feat_name in set(old_art["additional_features"].keys()) | set(new_art["additional_features"].keys()):
                old_value = old_art["additional_features"].get(feat_name, 0)
                new_value = new_art["additional_features"].get(feat_name, 0)
                if old_value != new_value:
                    changes.append(f"Артефакт '{name}': доп. характеристика '{feat_name}' изменена с {old_value} на {new_value}")
    
    return changes

def check_for_updates(cache_file: str = "artifacts_cache.json") -> tuple[Optional[List[Dict[str, Any]]], str]:
    """
    Проверяет наличие обновлений данных артефактов
    Возвращает: (данные, сообщение)
    """
    logger.info("Проверка обновлений данных артефактов")
    
    if not check_internet_connection():
        logger.warning("Нет интернет-соединения")
        return None, "Нет интернет-соединения"
    
    try:
        # Загружаем текущие данные
        current_data = load_cached_artifacts(cache_file)
        
        # Загружаем новые данные
        loader = StalcraftDataLoader()
        new_data = loader.load_all_artifacts()
        
        if not new_data:
            logger.error("Не удалось загрузить новые данные")
            return None, "Не удалось загрузить новые данные"
        
        if current_data is None:
            # Файл кэша не найден, сохраняем новые данные
            logger.info("Кэш не найден, сохраняем новые данные")
            if save_artifacts_to_cache(new_data, cache_file):
                return new_data, "Данные успешно загружены"
            else:
                return None, "Не удалось сохранить данные"
        
        # Сравниваем данные
        changes = compare_artifacts(current_data, new_data)
        
        if changes:
            logger.info(f"Найдено {len(changes)} изменений")
            return new_data, changes
        else:
            logger.info("Обновлений не найдено")
            return current_data, "Обновлений не найдено"
            
    except Exception as e:
        logger.error(f"Ошибка при проверке обновлений: {e}")
        return None, f"Ошибка при проверке обновлений: {e}"

def auto_update_artifacts(cache_file: str = "artifacts_cache.json") -> tuple[Optional[List[Dict[str, Any]]], str]:
    """
    Автоматически проверяет и обновляет данные артефактов
    Возвращает: (данные, сообщение)
    """
    logger.info("Автоматическая проверка обновлений")
    
    # Проверяем наличие кэша
    if not os.path.exists(cache_file):
        logger.info("Кэш не найден, загружаем данные впервые")
        if not check_internet_connection():
            return None, "Нет интернет-соединения. Файл кэша не найден."
        
        loader = StalcraftDataLoader()
        artifacts = loader.load_all_artifacts()
        if artifacts and save_artifacts_to_cache(artifacts, cache_file):
            return artifacts, "Данные успешно загружены впервые"
        else:
            return None, "Не удалось загрузить данные"
    
    # Проверяем обновления
    new_data, message = check_for_updates(cache_file)
    
    if isinstance(message, list):  # Есть изменения
        logger.info("Обнаружены изменения, архивируем старый кэш")
        archive_old_cache(cache_file)
        if save_artifacts_to_cache(new_data, cache_file):
            return new_data, f"Обновлено {len(message)} изменений"
        else:
            return None, "Не удалось сохранить обновленные данные"
    
    return new_data, message

def load_stalcraft_artifacts(cache_file: str = "artifacts_cache.json") -> List[Dict[str, Any]]:
    """
    Удобная функция для загрузки артефактов с использованием кэша
    """
    logger.info(f"Загрузка артефактов с кэшем: {cache_file}")
    
    # Проверяем, есть ли кэш
    if os.path.exists(cache_file):
        try:
            logger.debug(f"Найден кэш: {cache_file}")
            with open(cache_file, 'r', encoding='utf-8') as f:
                artifacts = json.load(f)
            logger.info(f"Загружено {len(artifacts)} артефактов из кэша")
            print(f"Загружено {len(artifacts)} артефактов из кэша")
            return artifacts
        except Exception as e:
            logger.error(f"Ошибка при загрузке кэша {cache_file}: {e}")
            print(f"Ошибка при загрузке кэша: {e}")
    
    # Если кэша нет или он поврежден, загружаем заново
    logger.info("Кэш не найден или поврежден, загружаем заново")
    loader = StalcraftDataLoader()
    if loader.update_artifacts_cache(cache_file):
        return load_stalcraft_artifacts(cache_file)
    else:
        logger.error("Не удалось загрузить артефакты")
        print("Не удалось загрузить артефакты")
        return []

if __name__ == "__main__":
    # Пример использования
    logger.info("Запуск StalcraftDataLoader в режиме тестирования")
    loader = StalcraftDataLoader()
    
    # Загружаем все артефакты
    artifacts = loader.load_all_artifacts()
    
    # Сохраняем в файл
    if artifacts:
        loader.save_artifacts_to_file(artifacts, "stalcraft_artifacts.json")
        
        # Выводим первые несколько артефактов для проверки
        print("\nПервые 5 артефактов:")
        for i, artifact in enumerate(artifacts[:5]):
            print(f"{i+1}. {artifact['name']}")
            print(f"   Баффы: {artifact['buffs']}")
            print(f"   Дебаффы: {artifact['debuffs']}")
            print()
    else:
        logger.warning("Не удалось загрузить артефакты") 