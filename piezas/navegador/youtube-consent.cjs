// Dismiss only an explicit reject-consent button, including YouTube's longer aria labels.
module.exports=async function rejectConsent(page,timeout=10000){
 const reject=page.getByRole('button',{name:/rechazar|reject/i}).filter({visible:true}).first();
 if(!await reject.waitFor({state:'visible',timeout}).then(()=>true).catch(()=>false))return false;
 await reject.click({timeout:8000});
 await page.locator('ytd-consent-bump-v2-lightbox:visible').waitFor({state:'hidden',timeout:12000}).catch(()=>{});
 return true;
};
