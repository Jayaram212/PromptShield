'use strict';
const vscode=require('vscode'), engine=require('./engine.js');
exports.activate=function(context){
  context.subscriptions.push(vscode.commands.registerCommand('promptshield.review',async()=>{
    const editor=vscode.window.activeTextEditor;
    if(!editor)return vscode.window.showWarningMessage('Open a text document first.');
    const text=editor.document.getText(editor.selection.isEmpty?undefined:editor.selection);
    if(!text.trim())return vscode.window.showWarningMessage('Choose a nonempty snippet.');
    try {
      const result=engine.scan(text);
      const preview=await vscode.workspace.openTextDocument({content:result.masked,language:'plaintext'});
      await vscode.window.showTextDocument(preview,{preview:false,viewColumn:vscode.ViewColumn.Beside});
      const note='PromptShield masked '+result.hits.length+' values. '+result.warnings.length+' instruction warnings. Review before sharing.';
      if(result.warnings.length)vscode.window.showWarningMessage(note);
      else vscode.window.showInformationMessage(note);
    }catch{vscode.window.showWarningMessage('The preview could not be generated. Select a smaller text snippet.');}
  }));
};
