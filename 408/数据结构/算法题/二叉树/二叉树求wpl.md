```c
#include<stdio.h>
#include<stdlib.h>

typedef struct Tree{
    int data;
    struct Tree *left,*right;
}Tree,*LinkTree;

LinkTree build(int i,int n)
{
    if(i > n) return NULL;
    
    Tree *t = (LinkTree)malloc(sizeof(Tree));
    t -> data = i;
    t -> left = build(i*2,n);
    t -> right = build(i*2 + 1,n);
    return t;
}

void proprint(LinkTree T)
{
    if(T == NULL) return ;
    
    proprint(T -> left);
    printf("%d ",T -> data);
    proprint(T -> right);
}
int solve(LinkTree tree,int deep)
{
    if(tree -> left == NULL && tree -> right == NULL)
    {
        int sum = tree -> data * deep;
        printf("%d %d\n",tree -> data,sum);
        return sum;
    }
    int sum = 0;
    if(tree -> left !=NULL){
        sum += solve(tree -> left,deep + 1);
        
    }
    sum += tree -> data * deep;
    
    if(tree -> right != NULL){
        sum += solve(tree -> right ,deep + 1);
        
    }
    return sum;
}
int main(){
    int n = 10;
    Tree *root = build(1,n);
    proprint(root);
    printf("\n");
    printf("%d",solve(root,0));
}
```