/**
 * ЕДИНАЯ ТОЧКА ВХОДА В ПРИЛОЖЕНИЕ (Application Bootstrap)
 * Связывает точку входа с архитектурным ядром Application и регистрирует контроллеры с ленивой загрузкой
 */

import { Application } from './core/Application.js';

// 1. Создаем экземпляр ядра приложения
const app = new Application();

// 2. Регистрируем контроллеры в реестре (модули будут скачиваться браузером ТОЛЬКО при наличии элементов в DOM)
app
  // Общий контроллер для всех страниц (шапка, меню, плавный скролл, кнопка "наверх")
  .register('common', () => import('./controllers/CommonController.js'), 'body')
  // Интерактивный 3D/SVG конфигуратор канатов и заделок
  .register('configurator', () => import('./controllers/ConfiguratorController.js'), '#configurator, .configurator')
  .register('services', () => import('./controllers/ServicesController.js'), '[data-service-mode]')
  // Каталог товаров и фильтрация
  .register('catalog', () => import('./controllers/CatalogController.js'), '[data-catalog]')
  // Форма авторизации в административную панель
  .register('login', () => import('./controllers/LoginController.js'), '#admin-login-form')
  // Панель управления администратора
  .register('admin', () => import('./controllers/AdminController.js'), '.admin')
  // Клиентская авторизация и регистрация (B2C / B2B)
  .register('customer-auth', () => import('./controllers/CustomerAuthController.js'), '[data-customer-auth]')
  // Личный кабинет покупателя (/account/)
  .register('account', () => import('./controllers/AccountController.js'), '[data-account-app]')
  // Корзина покупателя (/cart/)
  .register('cart', () => import('./controllers/CartController.js'), '[data-cart-app]');

// 3. Экспортируем в глобальную область для отладки в консоли браузера
window.RopeApp = app;

// 4. Запуск жизненного цикла приложения при готовности DOM дерева
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => app.start());
} else {
  app.start();
}

export default app;
