export default async ({ slidep, fs }) => {
  const deck = await slidep.open('无言以对-Beta发布会.pptx');
  const names = ['03.slide', '04.slide', '05.slide', '06.slide', '07.slide', '08.slide', '09.slide'];
  for (const name of names) {
    const { pageIndex, slideCount } = await deck.page.append({ dslFile: 'slides/' + name });
    const receipt = JSON.stringify({ source: name, pageIndex, slideCount });
    fs.appendFileSync('write-progress.jsonl', receipt + '\n');
    console.log(receipt);
  }
  return { written: names.length };
};
