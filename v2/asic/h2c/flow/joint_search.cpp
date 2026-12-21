#include <queue>
#include <vector>
#include <algorithm>
#include <tuple>
using namespace std;
// Cost volume comprises four metal layers and three via masks.
extern "C" int search(int nx,int ny,int a,int b,unsigned char *cost,int *path){
 int n=nx*ny;
 vector<int>d(4*n,1<<29),prev(4*n,-1);
 using Q=tuple<int,int,int>;
 priority_queue<Q,vector<Q>,greater<Q>> q;
 if(!cost[a]||!cost[b])return 0;
 d[a]=0;q.emplace(0,0,a);
 while(!q.empty()){
  auto [f,g,u]=q.top();q.pop();
  if(g!=d[u])continue;
  if(u==b){
   int len=0;
   while(u!=-1){path[len++]=u;u=prev[u];}
   return len;
  }
  int l=u/n,x=u%n/ny,y=u%ny;
  for(int delta:{ny,-ny,1,-1,n,-n}){
   int v=u+delta;
   if(v<0||v>=4*n||!cost[v])continue;
   int L=v/n,X=v%n/ny,Y=v%ny;
   if(abs(X-x)+abs(Y-y)+abs(L-l)!=1)continue;
   int h=g+cost[v];
   if(l!=L){
    int c=cost[4*n+min(v,u)];
    if(!c)continue;
    h+=18+c;
   }else{
    if((X!=x)!=(l%2==0))h+=1;
    if(prev[u]>=0 && u-prev[u]!=delta)h+=3;
   }
   if(h>=d[v])continue;
   d[v]=h; prev[v]=u;
   q.emplace(h+abs(X-b%n/ny)+abs(Y-b%ny)+19*abs(L-b/n),h,v);
  }
 }
 return 0;
}
