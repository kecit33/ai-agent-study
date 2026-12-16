export default async ({ slidep, fs }) => {
  const deck = await slidep.open('无言以对-Beta发布会.pptx');
  // pageIndex 与文件名序号差 1：01.slide -> 0
  const targets = [
    { name: '01.slide', index: 0 },
    { name: '03.slide', index: 2 },
    { name: '04.slide', index: 3 },
    { name: '05.slide', index: 4 },
    { name: '06.slide', index: 5 },
    { name: '07.slide', index: 6 },
    { name: '08.slide', index: 7 },
  ];
  for (const { name, index } of targets) {
    const r = await deck.page.replace({ pageIndex: index, dslFile: 'slides/' + name });
    console.log(JSON.stringify({ source: name, pageIndex: r.pageIndex, slideCount: r.slideCount }));
  }
  return { revised: targets.length };
};
