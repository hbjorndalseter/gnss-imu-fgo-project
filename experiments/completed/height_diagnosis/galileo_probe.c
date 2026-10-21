/* Independent C RINEX/Kepler/atmosphere primitives; no position fitting.
 * Explicit I/NAV E1/E5b clock/BGD pairing follows the Galileo ICD rather
 * than the historical native pntpos single-frequency BGD shortcut. */
#include "rtklib.h"
int main(int argc,char **argv) {
 obs_t obs={0};nav_t nav={0};sta_t sta={0};gtime_t zero={0};
 double receiver[3];int wanted[60],nw=0,i,n,ep=0,j,k;FILE *selection,*output;
 if(argc!=5)return 2;
 selection=fopen(argv[3],"r");if(!selection)return 3;
 while(nw<60&&fscanf(selection,"%d",&wanted[nw])==1)nw++;
 fclose(selection);if(nw!=60)return 4;
 if(!readrnxt(argv[1],1,zero,zero,0,"-EL1C -GL1C",&obs,&nav,&sta))return 5;
 matcpy(receiver,sta.pos,3,1);
 if(!readrnxt(argv[2],1,zero,zero,0,"",&obs,&nav,&sta))return 6;
 sortobs(&obs);
 output=fopen(argv[4],"wx");if(!output)return 7;
 fprintf(output,"index,satellite,raw_code,toe,source,health,c_accuracy_index,bgd,x,y,z,clock,iono,trop,elevation,residual\n");
 for(i=0;i<obs.n;i+=n,ep++) {
  int selected=0;
  for(n=1;i+n<obs.n&&fabs(timediff(obs.data[i+n].time,obs.data[i].time))<.001;n++);
  for(k=0;k<nw;k++)if(wanted[k]==ep)selected=1;
  if(!selected)continue;
  for(j=0;j<n;j++) {
   const obsd_t *o=obs.data+i+j;const eph_t *eph=NULL;
   double best=1e20,dt,rs[3],clock,var,pos[3],az[2],los[3],r,ion,trop,bgd;
   gtime_t tx;char id[8];int sys=satsys(o->sat,NULL);
   if(sys!=SYS_GAL||o->code[0]!=CODE_L1C||o->P[0]<=0)continue;
   tx=timeadd(o->time,-o->P[0]/CLIGHT);
   for(k=0;k<nav.n;k++) {
    const eph_t *candidate=nav.eph+k;
    if(candidate->sat!=o->sat||!(candidate->code&5)||(candidate->code&0x300)!=0x200)continue;
    dt=fabs(timediff(tx,candidate->toe));
    if(dt<=best){best=dt;eph=candidate;}
   }
   if(!eph)continue;
   tx=timeadd(tx,-eph2clk(tx,eph));
   eph2pos(tx,eph,rs,&clock,&var);
   ecef2pos(receiver,pos);r=geodist(rs,receiver,los);satazel(pos,los,az);
   ion=ionmodel(o->time,nav.ion_gps,pos,az);trop=tropmodel(o->time,pos,az,.7);
   bgd=eph->tgd[1];satno2id(o->sat,id);
   fprintf(output,"%d,%s,%.9f,%.9f,%d,%d,%.9f,%.15g,%.9f,%.9f,%.9f,%.15g,%.12f,%.12f,%.12f,%.9f\n",ep,id,o->P[0],time2gpst(eph->toe,NULL),eph->code,eph->svh,eph->sva,bgd,rs[0],rs[1],rs[2],clock,ion,trop,az[1],o->P[0]-CLIGHT*bgd-(r-CLIGHT*clock+ion+trop));
  }
 }
 fclose(output);freeobs(&obs);freenav(&nav,0xff);return 0;
}
