// Match unchanged lines first, then pair deletions and additions within each gap.
function compareClauses(before,after){
  const split=s=>s.trim()?s.trim().split(/\r?\n/).map(x=>x.trim()):[]
  const a=split(before),b=split(after),m=a.length,n=b.length
  if(m+n>12000||m*n>6000000)throw RangeError('Compare a smaller section at a time.')
  const table=Array.from({length:m+1},()=>new Uint16Array(n+1))
  for(let i=m-1;i>=0;i--)for(let j=n-1;j>=0;j--){
    table[i][j]=a[i]===b[j]?1+table[i+1][j+1]:Math.max(table[i+1][j],table[i][j+1])
  }
  const changes=[]
  let i=0,j=0
  while(i<m||j<n){
    if(i<m&&j<n&&a[i]===b[j]){i++;j++;continue}
    const x=i,y=j
    while((i<m||j<n)&&(i===m||j===n||a[i]!==b[j])){
      if(j===n||(i<m&&table[i+1][j]>=table[i][j+1]))i++
      else j++
    }
    for(let k=0;k<Math.max(i-x,j-y);k++){
      const old=x+k<i,newer=y+k<j
      changes.push([old&&newer?'Changed':old?'Removed':'Added',old?'Earlier line '+(x+k+1)+' — '+a[x+k]:'',newer?'Revised line '+(y+k+1)+' — '+b[y+k]:''].filter(Boolean).join('\n'))
    }
  }
  return changes
}
