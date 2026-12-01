const path=require('node:path');
const {pathToFileURL}=require('node:url');
// Модули сайта подключаются без ?v= (кеш отключён на сервере), поэтому и проверки грузят их по чистому пути.
module.exports=file=>import(pathToFileURL(path.resolve(__dirname,'../js',file.split('?')[0])).href);
