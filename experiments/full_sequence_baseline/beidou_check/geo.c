#include "rtklib.h"
int main(int argc,char**argv){
  nav_t nav={0}; obs_t obs={0}; sta_t sta;
  if(!readrnx(argv[1],1,"",&obs,&nav,&sta)){printf("read fail\n");return 1;}
  int prns[]={1,2,3,4,5,59,60,6,9,27}; double off[]={-1800,0,1234.5,3600};
  for(int k=0;k<10;k++){ int sat=satno(SYS_CMP,prns[k]);
    for(int j=0;j<4;j++){ gtime_t t=gpst2time(2158,95600.0+off[j]);
      eph_t *e=NULL; double best=1e9; for(int i=0;i<nav.n;i++){ if(nav.eph[i].sat!=sat) continue; double d=fabs(timediff(nav.eph[i].toe,t)); if(d<=best){best=d;e=nav.eph+i;} }
      if(!e||best>21601) continue; double rs[3],dts,var; eph2pos(t,e,rs,&dts,&var);
      printf("%d %.6f %.6f %.6f %.6f %.15e\n",prns[k],95600.0+off[j],rs[0],rs[1],rs[2],dts);}}
  return 0;}
