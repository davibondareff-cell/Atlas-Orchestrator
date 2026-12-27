const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const elements={};
function getElementById(id){
 return elements[id]??={value:'',options:[],add(item){this.options.push(item);if(this.options.length===1)this.value=item.value},
 get selectedIndex(){return this.options.findIndex(o=>o.value===this.value)}};
}
const context=vm.createContext({document:{getElementById},Option:function(name,value){this.value=value}});
const run=src=>vm.runInContext(src,context);
run(fs.readFileSync(__dirname+'/video.html','utf8').split('<script>')[1].split('</script>')[0]);
assert.equal(elements.model.options.length,9);
assert.ok(elements.save.disabled);
for(const [name,label] of [['Runway Gen-3','Runway'],['Luma','Luma Dream Machine'],['FLUX','Universal'],['LTX-Video','LTX Video'],['Pika','Pika Labs']]){
 context.name=name;
 run('importProject({aiPlatform:name,promptText:"test"})');
 assert.equal(elements.model.value,label);
 assert.equal(run('project().sourceModel'),name);
}
run('importProject({promptText:"Destino previsto: Midjourney. Revisar sintaxis"})');
assert.equal(elements.model.value,'Midjourney');
run('area.value="Orbita --motion low";strength.value="high"');
assert.equal(run('output()'),'Orbita --motion high');
const saved=run('JSON.stringify(project())');
run('importProject('+saved+')');
assert.equal(run('JSON.stringify(project())'),saved);
run('model.value="Kling";model.onchange()');
assert.equal(run('output()'),'Orbita');
run('importProject({output:"escena",model:"Wan",mode:"animacion"})');
assert.equal(run('project().mode'),'animacion');
assert.throws(()=>run('importProject({promptText:""})'));
assert.throws(()=>run('importProject({schema:"wrong",promptText:"test"})'));
assert.equal(run('output()'),'escena');
console.log('PASS: catalog, aliases, fallback, TXT, motion, JSON round trip, switching, PromptLab, invalid inputs');
