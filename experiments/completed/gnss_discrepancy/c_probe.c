/* Diagnostic access to pinned RTKLIB's static residual/solution routines.
 * Upstream pntpos.c is included from the external build, never vendored. */
#include "pntpos.c"
int main(int argc,char **argv) {
 obs_t obs={0};nav_t nav={0};sta_t sta={0};gtime_t zero={0};
 double receiver[3];int i,n,ep=0;FILE *measure,*solution;
 prcopt_t opt=prcopt_default;
 if(argc!=5)return 2;
 if(!readrnxt(argv[1],1,zero,zero,0,"",&obs,&nav,&sta))return 3;
 matcpy(receiver,sta.pos,3,1);
 if(!readrnxt(argv[2],1,zero,zero,0,"",&obs,&nav,&sta))return 4;
 sortobs(&obs);uniqnav(&nav);
 opt.navsys=SYS_GPS;opt.elmin=10*D2R;opt.ionoopt=IONOOPT_BRDC;opt.tropopt=TROPOPT_SAAS;
 measure=fopen(argv[3],"w");solution=fopen(argv[4],"w");if(!measure||!solution)return 5;
 fprintf(measure,"epoch,sow,sat,raw_code,corrected_code,x,y,z,clock,range,iono,trop,residual,variance,elevation,rx,ry,rz\n");
 fprintf(solution,"epoch,sow,accepted,x,y,z,clock_m,ns,reason\n");
 for(i=0;i<obs.n&&ep<330;i+=n,ep++) {
  obsd_t gps[MAXOBS];int count=0,j,k,ns,nv,row=0,svh[MAXOBS],vsat[MAXOBS];
  double rs[MAXOBS*6],dts[MAXOBS*2],vare[MAXOBS],v[MAXOBS+4],H[NX*(MAXOBS+4)],var[MAXOBS+4],azel[MAXOBS*2],resp[MAXOBS],x[NX]={0};
  sol_t sol={0};char msg[256]="";int accepted;
  for(n=1;i+n<obs.n&&n<MAXOBS;n++)if(fabs(timediff(obs.data[i+n].time,obs.data[i].time))>0.001)break;
  if(!(ep<30||(ep>=300&&ep<330)))continue;
  for(j=0;j<n;j++)if(satsys(obs.data[i+j].sat,NULL)==SYS_GPS)gps[count++]=obs.data[i+j];
  satposs(obs.data[i].time,gps,count,&nav,EPHOPT_BRDC,rs,dts,vare,svh);
  matcpy(x,receiver,3,1);
  nv=rescode(1,gps,count,rs,dts,vare,svh,&nav,x,&opt,v,H,var,azel,vsat,resp,&ns);
  for(j=0;j<count;j++)if(vsat[j]) {
   double e[3],pos[3],r=geodist(rs+j*6,receiver,e),ion,trp,vi,vt,vm,P;
   ecef2pos(receiver,pos);ionocorr(gps[j].time,&nav,gps[j].sat,pos,azel+j*2,opt.ionoopt,&ion,&vi);
   tropcorr(gps[j].time,&nav,pos,azel+j*2,opt.tropopt,&trp,&vt);
   P=prange(gps+j,&nav,azel+j*2,1,&opt,&vm);
   fprintf(measure,"%d,%.6f,%d,%.9f,%.9f,%.9f,%.9f,%.9f,%.15g,%.9f,%.9f,%.9f,%.9f,%.9f,%.12f,%.6f,%.6f,%.6f\n",ep,time2gpst(gps[j].time,NULL),gps[j].sat,gps[j].P[0],P,rs[j*6],rs[j*6+1],rs[j*6+2],dts[j*2],r,ion,trp,resp[j],var[row++],azel[j*2+1],receiver[0],receiver[1],receiver[2]);
  }
  for(k=0;k<3;k++)sol.rr[k]=receiver[k];
  accepted=estpos(gps,count,rs,dts,vare,svh,&nav,&opt,&sol,azel,vsat,resp,msg);
  fprintf(solution,"%d,%.6f,%d,%.9f,%.9f,%.9f,%.9f,%d,%s\n",ep,time2gpst(obs.data[i].time,NULL),accepted,sol.rr[0],sol.rr[1],sol.rr[2],sol.dtr[0]*CLIGHT,sol.ns,msg);
  (void)nv;
 }
 fclose(measure);fclose(solution);freeobs(&obs);freenav(&nav,0xff);return 0;
}
