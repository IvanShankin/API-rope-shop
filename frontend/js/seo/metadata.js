import { seoConfig } from './config.js';

// Texts describe existing services; no invented prices, ratings or company details.
export const pages = {
  '/': {
    de: ['Seile und professioneller Spleißservice | Rope-Pro-Line', 'Seile, Spleißarbeiten und individuelle Seillösungen von Rope-Pro-Line. Entdecken Sie den Katalog und konfigurieren Sie Ihre Anfrage.'],
    en: ['Ropes and professional splicing | Rope-Pro-Line', 'Ropes, professional splicing and individual rope solutions. Explore the Rope-Pro-Line catalogue and configure your enquiry.'],
    ru: ['Канаты и профессиональное сращивание | Rope-Pro-Line', 'Канаты, профессиональное сращивание и индивидуальные решения Rope-Pro-Line. Выберите канат в каталоге и рассчитайте свою заявку.'],
    cs: ['Lana a profesionální splétání | Rope-Pro-Line', 'Lana, profesionální splétání a individuální lanová řešení od Rope-Pro-Line. Prohlédněte si katalog a nakonfigurujte svou poptávku.'],
    fr: ['Cordages et épissage professionnel | Rope-Pro-Line', 'Cordages, épissage professionnel et solutions de cordage sur mesure. Découvrez le catalogue Rope-Pro-Line et configurez votre demande.'],
  },
  '/catalog/': {
    de: ['Seilkatalog: Kategorien und Auswahl | Rope-Pro-Line', 'Entdecken Sie die Seilkategorien von Rope-Pro-Line. Vergleichen Sie die verfügbaren Modelle und wählen Sie ein Seil für Ihre Anwendung.'],
    en: ['Rope catalogue: categories and selection | Rope-Pro-Line', 'Explore rope categories from Rope-Pro-Line. Compare available models and choose a rope for your application.'],
    ru: ['Каталог канатов: категории и выбор | Rope-Pro-Line', 'Категории канатов Rope-Pro-Line. Сравните доступные модели и выберите канат для своей задачи.'],
    cs: ['Katalog lan: kategorie a výběr | Rope-Pro-Line', 'Prohlédněte si kategorie lan Rope-Pro-Line. Porovnejte dostupné modely a vyberte lano pro své použití.'],
    fr: ['Catalogue de cordages : catégories et choix | Rope-Pro-Line', 'Découvrez les catégories de cordages Rope-Pro-Line. Comparez les modèles disponibles et choisissez le cordage adapté à votre usage.'],
  },
  '/category/': {
    de: ['Seile: Modelle und Durchmesser | Rope-Pro-Line', 'Vergleichen Sie Seile, Durchmesser und Eigenschaften im Katalog von Rope-Pro-Line und stellen Sie Ihre Anfrage zusammen.'],
    en: ['Ropes: models and diameters | Rope-Pro-Line', 'Compare ropes, diameters and specifications in the Rope-Pro-Line catalogue and prepare your enquiry.'],
    ru: ['Канаты: модели и диаметры | Rope-Pro-Line', 'Сравните канаты, диаметры и характеристики в каталоге Rope-Pro-Line и подготовьте свою заявку.'],
    cs: ['Lana: modely a průměry | Rope-Pro-Line', 'Porovnejte lana, průměry a parametry v katalogu Rope-Pro-Line a připravte si poptávku.'],
    fr: ['Cordages : modèles et diamètres | Rope-Pro-Line', 'Comparez cordages, diamètres et caractéristiques dans le catalogue Rope-Pro-Line et préparez votre demande.'],
  },
  '/configurator/': {
    de: ['Seil- und Spleißkonfiguratoren | Rope-Pro-Line', 'Konfigurieren Sie Seile, Schlaufen und Spleißarbeiten. Wählen Sie die verfügbaren Optionen und senden Sie Ihre individuelle Anfrage an Rope-Pro-Line.'],
    en: ['Rope and splicing configurators | Rope-Pro-Line', 'Configure ropes, loops and splicing work. Select the available options and send your individual enquiry to Rope-Pro-Line.'],
    ru: ['Конфигураторы канатов и сращивания | Rope-Pro-Line', 'Настройте канат, петли и работы по сращиванию. Выберите доступные параметры и отправьте индивидуальную заявку в Rope-Pro-Line.'],
    cs: ['Konfigurátory lan a splétání | Rope-Pro-Line', 'Nakonfigurujte lana, oka a splétací práce. Vyberte dostupné možnosti a pošlete Rope-Pro-Line svou individuální poptávku.'],
    fr: ['Configurateurs de cordages et d’épissures | Rope-Pro-Line', 'Configurez cordages, boucles et travaux d’épissure. Choisissez les options disponibles et envoyez votre demande personnalisée à Rope-Pro-Line.'],
  },
  '/b2b/': {
    de: ['Seile und Spleißarbeiten für Unternehmen | Rope-Pro-Line', 'Individuelle Seillösungen und Spleißarbeiten für Unternehmen. Beschreiben Sie Ihre Anforderungen und fragen Sie bei Rope-Pro-Line an.'],
    en: ['Ropes and splicing for businesses | Rope-Pro-Line', 'Individual rope solutions and splicing services for businesses. Describe your requirements and contact Rope-Pro-Line.'],
    ru: ['Канаты и сращивание для бизнеса | Rope-Pro-Line', 'Индивидуальные решения из канатов и работы по сращиванию для бизнеса. Опишите задачу и отправьте запрос в Rope-Pro-Line.'],
    cs: ['Lana a splétání pro firmy | Rope-Pro-Line', 'Individuální lanová řešení a splétací práce pro firmy. Popište své požadavky a pošlete poptávku Rope-Pro-Line.'],
    fr: ['Cordages et épissage pour les entreprises | Rope-Pro-Line', 'Solutions de cordage sur mesure et services d’épissure pour les entreprises. Décrivez vos besoins et contactez Rope-Pro-Line.'],
  },
  '/b2c/': {
    de: ['Seile und Spleißservice für Privatkunden | Rope-Pro-Line', 'Seile und individuelle Spleißarbeiten für Privatkunden. Teilen Sie Rope-Pro-Line Ihre Wünsche für Ihr Projekt mit.'],
    en: ['Ropes and splicing for private customers | Rope-Pro-Line', 'Ropes and individual splicing services for private customers. Tell Rope-Pro-Line what you need for your project.'],
    ru: ['Канаты и сращивание для частных клиентов | Rope-Pro-Line', 'Канаты и индивидуальные работы по сращиванию для частных клиентов. Расскажите Rope-Pro-Line о своей задаче.'],
    cs: ['Lana a splétání pro soukromé zákazníky | Rope-Pro-Line', 'Lana a individuální splétací práce pro soukromé zákazníky. Napište Rope-Pro-Line, co pro svůj projekt potřebujete.'],
    fr: ['Cordages et épissage pour les particuliers | Rope-Pro-Line', 'Cordages et services d’épissure sur mesure pour les particuliers. Dites à Rope-Pro-Line ce dont vous avez besoin pour votre projet.'],
  },
  '/charity/': {
    de: ['Soziales Engagement: 1 € pro Auftrag | Rope-Pro-Line', 'Von jedem Auftrag spendet Rope-Pro-Line 1 € an Tierheime und für die Unterstützung älterer Menschen. Fotos unserer Hilfsaktionen.'],
    en: ['Charity: 1 € from every order | Rope-Pro-Line', 'Rope-Pro-Line donates 1 € from every order to animal shelters and to support older people. See photos of our charity work.'],
    ru: ['Благотворительность: 1 € с каждого заказа | Rope-Pro-Line', 'С каждого заказа Rope-Pro-Line перечисляет 1 € приютам для животных и на поддержку пожилых людей. Фотографии наших благотворительных акций.'],
    cs: ['Charita: 1 € z každé objednávky | Rope-Pro-Line', 'Z každé objednávky věnuje Rope-Pro-Line 1 € útulkům pro zvířata a na podporu seniorů. Fotografie naší charitativní pomoci.'],
    fr: ['Engagement solidaire : 1 € par commande | Rope-Pro-Line', 'Pour chaque commande, Rope-Pro-Line reverse 1 € aux refuges pour animaux et au soutien des personnes âgées. Découvrez les photos de nos actions.'],
  },
};

export function pagePath(pathname) {
  if (/^\/index(?:\.html|\/)?$/.test(pathname)) return '/';
  // /charity/ — папка charity/index.html (nginx отдаёт её без правки конфига)
  if (/^\/charity(?:\/(?:index\.html)?)?$/.test(pathname)) return '/charity/';
  return pathname.replace(/\.html$/, '/').replace(/^(\/(?:catalog|category|configurator|b2b|b2c))$/, '$1/');
}

export function canonicalUrl(input, language, origin) {
  const source = new URL(input);
  const url = new URL(pagePath(source.pathname), origin || source.origin);
  if (url.pathname === '/category/' && source.searchParams.has('group')) {
    url.searchParams.set('group', source.searchParams.get('group'));
  }
  if (language !== seoConfig.defaultLanguage) url.searchParams.set('lang', language);
  return url.href;
}

export function pageMetadata(path, language, categoryName = '') {
  const row = pages[path]?.[language];
  if (!row) return null;
  if (path !== '/category/' || !categoryName) return { title: row[0], description: row[1] };
  const suffix = { de: 'Seilkatalog', en: 'Rope catalogue', ru: 'Каталог канатов', cs: 'Katalog lan', fr: 'Catalogue de cordages' }[language];
  return { title: `${categoryName} | ${suffix} | Rope-Pro-Line`, description: `${categoryName}. ${row[1]}` };
}
